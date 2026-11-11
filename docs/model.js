// Mirror of nearthesis/scenario.py::project — keep the two in sync
// (tests/test_scenario.py runs both on the same inputs and compares).
(function (root) {
  const KEYS = ["years", "supply_near", "inflation_rate", "gas_fees_usd", "gas_fee_growth",
    "burn_share", "intents_volume_usd", "intents_volume_growth", "buyback_rate",
    "price_usd", "price_growth"];

  function project(a) {
    for (const k of KEYS) if (!(k in a)) throw new Error("missing assumption " + k);
    let supply = +a.supply_near;
    const years = [];
    let breakeven = null, cumIssued = 0, cumAbsorbed = 0;
    for (let y = 1; y <= a.years; y++) {
      const price = a.price_usd * Math.pow(1 + a.price_growth, y - 1);
      const issuance = supply * a.inflation_rate;
      const gasUsd = a.gas_fees_usd * Math.pow(1 + a.gas_fee_growth, y);
      const burn = gasUsd * a.burn_share / price;
      const intentsUsd = a.intents_volume_usd * Math.pow(1 + a.intents_volume_growth, y);
      const buyback = intentsUsd * a.buyback_rate / price;
      const coverage = issuance ? (burn + buyback) / issuance : Infinity;
      years.push({ year: y, price_usd: price, supply_start: supply, issuance_near: issuance,
        gas_fees_usd: gasUsd, burn_near: burn, intents_volume_usd: intentsUsd,
        buyback_near: buyback, coverage, float_dilution: (issuance - burn - buyback) / supply });
      cumIssued += issuance;
      cumAbsorbed += burn + buyback;
      if (breakeven === null && coverage >= 1) breakeven = y;
      supply = supply + issuance - burn;
    }
    const f = years[0];
    const needed = f.issuance_near * f.price_usd - f.gas_fees_usd * a.burn_share;
    return {
      years, breakeven_year: breakeven, final_coverage: years[years.length - 1].coverage,
      cumulative_net_dilution: (cumIssued - cumAbsorbed) / a.supply_near,
      year1_intents_volume_for_breakeven_usd: a.buyback_rate > 0 ? needed / a.buyback_rate : null,
    };
  }

  root.NTModel = { project, KEYS };
  if (typeof module !== "undefined") module.exports = root.NTModel;
})(typeof window !== "undefined" ? window : globalThis);
