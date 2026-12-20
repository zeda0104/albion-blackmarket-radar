// 六大城資源精煉套利引擎、精煉專精 FCE 計算與循環批量模擬器
import {
  apiGetRefining,
  apiRefreshRefining,
  apiSaveManualRefiningPrice,
  apiAddLedger,
} from './api.js?v=20261220b';
import {
  calcExactRecycledBuyQty,
  formatNumber,
} from './utils.js?v=20261220b';

export const REFINING_FAMILIES = [
  { key: 'all', label: '全部資源', icon: '⚒️', cityShort: '六大城' },
  { key: 'PLANKS', label: '木板', rawLabel: '原木', icon: '🪵', bonusCity: 'Fort Sterling', cityShort: '白城', originShort: '綠城' },
  { key: 'LEATHER', label: '皮革', rawLabel: '生皮', icon: '🥋', bonusCity: 'Martlock', cityShort: '藍城', originShort: '黃城' },
  { key: 'CLOTH', label: '布料', rawLabel: '纖維', icon: '🧵', bonusCity: 'Lymhurst', cityShort: '綠城', originShort: '紫城' },
  { key: 'METALBAR', label: '金屬條', rawLabel: '礦石', icon: '⛓️', bonusCity: 'Thetford', cityShort: '紫城', originShort: '白城' },
  { key: 'STONEBLOCK', label: '石磚', rawLabel: '原石', icon: '🪨', bonusCity: 'Bridgewatch', cityShort: '黃城', originShort: '藍城' },
];

export const REFINING_BASE_FOCUS = {
  4: 54,
  5: 94,
  6: 164,
  7: 287,
  8: 503,
  9: 880,
  10: 1539,
  11: 2694,
  12: 4714,
};

export const REFINING_CITY_SHORT = {
  'Fort Sterling': '白城',
  Martlock: '藍城',
  Lymhurst: '綠城',
  Thetford: '紫城',
  Bridgewatch: '黃城',
  Caerleon: '紅城',
};

const ROYAL_FIVE = ['Fort Sterling', 'Martlock', 'Lymhurst', 'Thetford', 'Bridgewatch'];

export function useRefining(state, specs = null, ledger = null) {
  const { ref, computed } = window.Vue;
  const {
    refiningItems,
    refiningResources,
    isRefreshingRefining,
    refiningRefreshMsg,
    refiningFamily,
    refiningMajorTiers,
    refiningEnchants,
    refiningSearch,
    refiningUseFocus,
    refiningBuyMode,
    refiningSellTarget,
    refiningEmvDiscountOffPct,
    customEmvPrices,
    refiningDailyBonus,
    refiningTaxPct,
    refiningStationFee,
    refiningSortBy,
    refiningOnlyProfitable,
    refiningSpecs,
    showRefiningSpecsPanel,
    expandedRefiningId,
    refiningSimQtyMap,
    editingRefResKey,
    editingRefResPrice,
    isSavingManualRefRes,
    priceCheckerSearch,
    priceCheckerTier,
    priceCheckerPage,
    copyTextWithFeedback,
  } = state;

  const editingRefiningEmvId = ref(null);
  const editingRefiningEmvPrice = ref(null);

  const getRefiningEmvInfo = (item) => {
    if (!item) return { emvBase: 0, isManual: false, cityCount: 0 };
    const manual = Number((customEmvPrices.value || {})[item.out_api_id] || 0);
    if (manual > 0) {
      return { emvBase: manual, isManual: true, cityCount: 0 };
    }
    const prices = [];
    const cityMap = item.out_city_prices || {};
    for (const c of ROYAL_FIVE) {
      const p = Number((cityMap[c] || {}).sell_min || 0);
      if (p > 0) prices.push(p);
    }
    if (prices.length === 0) return { emvBase: 0, isManual: false, cityCount: 0 };
    prices.sort((a, b) => a - b);
    const mid = Math.floor(prices.length / 2);
    const emvBase = prices.length % 2 === 1
      ? prices[mid]
      : Math.round((prices[mid - 1] + prices[mid]) / 2);
    return { emvBase, isManual: false, cityCount: prices.length };
  };

  const startEditRefiningEmv = (item) => {
    if (!item) return;
    editingRefiningEmvId.value = item.out_api_id;
    editingRefiningEmvPrice.value = getRefiningEmvInfo(item).emvBase || null;
  };

  const cancelEditRefiningEmv = () => {
    editingRefiningEmvId.value = null;
    editingRefiningEmvPrice.value = null;
  };

  const saveCustomRefiningEmv = (item, clear = false) => {
    if (!item) return;
    const next = { ...(customEmvPrices.value || {}) };
    if (clear) {
      delete next[item.out_api_id];
      customEmvPrices.value = next;
      cancelEditRefiningEmv();
      if (specs && specs.saveSpecsToFile) specs.saveSpecsToFile(false);
      copyTextWithFeedback(`已清除 ${item.name} 手動預估價值，恢復暫估計算`, 'EMV 已重設');
      return;
    }
    const val = Math.round(Number(editingRefiningEmvPrice.value || 0));
    if (val <= 0) return;
    next[item.out_api_id] = val;
    customEmvPrices.value = next;
    cancelEditRefiningEmv();
    if (specs && specs.saveSpecsToFile) specs.saveSpecsToFile(false);
    copyTextWithFeedback(`${item.name} 預估價值已設為 ${val.toLocaleString()} 銀幣`, 'EMV 已鎖定');
  };

  const getRefiningSpec = (family, baseTier) => {
    const famMap = (refiningSpecs.value || {})[family];
    if (!famMap) return 100;
    const v = famMap[baseTier] !== undefined ? famMap[baseTier] : famMap[String(baseTier)];
    return v !== undefined ? Math.max(0, Math.min(100, Number(v) || 0)) : 100;
  };

  const setRefiningSpec = (family, baseTier, val) => {
    const clamped = Math.max(0, Math.min(100, parseInt(val, 10) || 0));
    const next = { ...(refiningSpecs.value || {}) };
    next[family] = { ...(next[family] || { 4: 100, 5: 100, 6: 100, 7: 100, 8: 100 }), [baseTier]: clamped };
    refiningSpecs.value = next;
    localStorage.setItem('albion_refining_specs', JSON.stringify(next));
    if (specs && specs.saveSpecsToFile) specs.saveSpecsToFile(false);
  };

  const setRefiningFamilyAllMax = (family, level = 100) => {
    const clamped = Math.max(0, Math.min(100, parseInt(level, 10) || 0));
    const next = { ...(refiningSpecs.value || {}) };
    next[family] = { 4: clamped, 5: clamped, 6: clamped, 7: clamped, 8: clamped };
    refiningSpecs.value = next;
    localStorage.setItem('albion_refining_specs', JSON.stringify(next));
    if (specs && specs.saveSpecsToFile) specs.saveSpecsToFile(false);
    copyTextWithFeedback(`已將該精煉路線 T4~T8 全設為 ${clamped} 級`, '精煉專精已更新');
  };

  const getRefiningFamilyTotalSpec = (family) => {
    let sum = 0;
    for (const t of [4, 5, 6, 7, 8]) sum += getRefiningSpec(family, t);
    return sum;
  };

  const refiningTotalSpecAll = computed(() => {
    return ['PLANKS', 'LEATHER', 'CLOTH', 'METALBAR', 'STONEBLOCK'].reduce(
      (sum, fam) => sum + getRefiningFamilyTotalSpec(fam),
      0
    );
  });

  const setAllRefiningSpecs = (level = 100) => {
    const clamped = Math.max(0, Math.min(100, parseInt(level, 10) || 0));
    const next = {};
    for (const fam of ['PLANKS', 'LEATHER', 'CLOTH', 'METALBAR', 'STONEBLOCK']) {
      next[fam] = { 4: clamped, 5: clamped, 6: clamped, 7: clamped, 8: clamped };
    }
    refiningSpecs.value = next;
    localStorage.setItem('albion_refining_specs', JSON.stringify(next));
    if (specs && specs.saveSpecsToFile) specs.saveSpecsToFile(false);
    copyTextWithFeedback(`已將全部 5 大資源 T4~T8 精煉專精設為 ${clamped} 級`, '精煉專精已更新');
  };

  const getRefiningTierFce = (family, baseTier) => {
    const own = getRefiningSpec(family, baseTier);
    const totalFam = getRefiningFamilyTotalSpec(family);
    return (own * 250) + (totalFam * 30);
  };

  const getRefiningTierFocusPreview = (family, baseTier, enchant = 0) => {
    const equiv = Number(baseTier || 4) + Number(enchant || 0);
    const baseF = REFINING_BASE_FOCUS[equiv] || 54;
    const fce = getRefiningTierFce(family, baseTier);
    const focusCost = Math.max(1, Math.round(baseF * Math.pow(0.5, fce / 10000.0)));
    const crafts10k = Math.floor(10000 / focusCost);
    return { focusCost, crafts10k, fce };
  };

  const calcRefiningRrr = (isFocus) => {
    const baseBonus = 0.58; // 皇家精煉加成城 (+40% 本地 + 18% 城鎮基礎)
    const focusBonus = isFocus ? 0.59 : 0.0;
    const dailyBonus = Math.max(0, Number(refiningDailyBonus.value || 0)) / 100.0;
    const total = baseBonus + focusBonus + dailyBonus;
    return total / (1.0 + total);
  };

  const refiningCurrentRrrNf = computed(() => calcRefiningRrr(false));
  const refiningCurrentRrrF = computed(() => calcRefiningRrr(true));

  const getRefiningFocusCost = (item) => {
    if (!item) return 54;
    const equiv = (item.base_tier || 4) + (item.enchant || 0);
    const baseF = REFINING_BASE_FOCUS[equiv] || item.base_focus || 54;
    const own = getRefiningSpec(item.family, item.base_tier);
    const totalFam = getRefiningFamilyTotalSpec(item.family);
    const fce = own * 250 + totalFam * 30;
    return Math.max(1, Math.round(baseF * Math.pow(0.5, fce / 10000.0)));
  };

  const getRefiningStationFee = (item) => {
    const rate = Math.max(0, Number(refiningStationFee.value || 0));
    if (!item || rate <= 0) return 0;
    const iv = Math.pow(2, (item.base_tier || 4) + (item.enchant || 0));
    return Math.round(iv * 0.1125 * (rate / 100.0));
  };

  const pickBestCityPrice = (cityMap, mode, bonusCity) => {
    if (!cityMap) return { price: 0, city: bonusCity || '', cityShort: REFINING_CITY_SHORT[bonusCity] || '-' };
    if (mode === 'bonus_city') {
      const p = Number((cityMap[bonusCity] || {}).sell_min || 0);
      if (p > 0) return { price: p, city: bonusCity, cityShort: REFINING_CITY_SHORT[bonusCity] || bonusCity };
    }
    // cheapest_royal (or fallback when bonus city missing)
    let bestP = 0;
    let bestC = '';
    for (const c of ROYAL_FIVE) {
      const p = Number((cityMap[c] || {}).sell_min || 0);
      if (p > 0 && (bestP === 0 || p < bestP)) {
        bestP = p;
        bestC = c;
      }
    }
    if (bestP <= 0) {
      const cp = Number((cityMap.Caerleon || {}).sell_min || 0);
      if (cp > 0) return { price: cp, city: 'Caerleon', cityShort: '紅城' };
    }
    return { price: bestP, city: bestC || bonusCity, cityShort: REFINING_CITY_SHORT[bestC || bonusCity] || '-' };
  };

  const pickSellCityPrice = (cityMap, targetMode, bonusCity, item = null) => {
    if (targetMode === 'emv_trade') {
      const info = getRefiningEmvInfo(item);
      const offPct = Math.min(90, Math.max(0, Number(refiningEmvDiscountOffPct.value || 0)));
      const price = info.emvBase > 0 ? Math.round(info.emvBase * (1 - offPct / 100.0)) : 0;
      return {
        price,
        city: 'emv_trade',
        cityShort: `玩家交易 -${offPct}%`,
        isEmvTrade: true,
        emvBase: info.emvBase,
        isManualEmv: info.isManual,
        emvCityCount: info.cityCount,
        discountOffPct: offPct,
      };
    }
    if (!cityMap) return { price: 0, city: bonusCity || '', cityShort: '-' };
    if (targetMode === 'bonus_city') {
      const p = Number((cityMap[bonusCity] || {}).sell_min || 0);
      return { price: p, city: bonusCity, cityShort: REFINING_CITY_SHORT[bonusCity] || bonusCity };
    }
    if (targetMode === 'best_city') {
      let bestP = 0;
      let bestC = '';
      for (const c of ROYAL_FIVE) {
        const p = Number((cityMap[c] || {}).sell_min || 0);
        if (p > bestP) {
          bestP = p;
          bestC = c;
        }
      }
      return { price: bestP, city: bestC || bonusCity, cityShort: REFINING_CITY_SHORT[bestC || bonusCity] || '-' };
    }
    // Specific city (Caerleon, Fort Sterling, etc.)
    const p = Number((cityMap[targetMode] || {}).sell_min || 0);
    return { price: p, city: targetMode, cityShort: REFINING_CITY_SHORT[targetMode] || targetMode };
  };

  const computeRefiningMetrics = (item) => {
    const rawPick = pickBestCityPrice(item.raw_city_prices, refiningBuyMode.value, item.bonus_city);
    const prevPick = pickBestCityPrice(item.prev_city_prices, refiningBuyMode.value, item.bonus_city);
    const sellPick = pickSellCityPrice(item.out_city_prices, refiningSellTarget.value, item.bonus_city, item);

    const hasAllQuotes = rawPick.price > 0 && prevPick.price > 0 && sellPick.price > 0;
    const rawInputCost = (rawPick.price > 0 && prevPick.price > 0)
      ? (item.raw_qty * rawPick.price + item.prev_qty * prevPick.price)
      : 0;

    const rrrNf = refiningCurrentRrrNf.value;
    const rrrF = refiningCurrentRrrF.value;
    const stationFee = getRefiningStationFee(item);
    const focusCost = getRefiningFocusCost(item);

    const unitCostNf = rawInputCost > 0 ? Math.round(rawInputCost * (1.0 - rrrNf)) + stationFee : 0;
    const unitCostF = rawInputCost > 0 ? Math.round(rawInputCost * (1.0 - rrrF)) + stationFee : 0;
    const isEmvTrade = refiningSellTarget.value === 'emv_trade';
    const effectiveTaxPct = isEmvTrade ? 0 : Math.max(0, Number(refiningTaxPct.value || 0));
    const feeFactor = 1.0 - (effectiveTaxPct / 100.0);
    const netRev = sellPick.price > 0 ? Math.round(sellPick.price * feeFactor) : 0;

    const profitNf = (hasAllQuotes && unitCostNf > 0) ? (netRev - unitCostNf) : 0;
    const profitF = (hasAllQuotes && unitCostF > 0) ? (netRev - unitCostF) : 0;
    const activeCost = refiningUseFocus.value ? unitCostF : unitCostNf;
    const activeProfit = refiningUseFocus.value ? profitF : profitNf;
    const activeRoi = (hasAllQuotes && activeCost > 0) ? Number(((activeProfit / activeCost) * 100).toFixed(1)) : 0;

    const netFocusGain = profitNf > 0 ? (profitF - profitNf) : profitF;
    const silverPerFocus = (hasAllQuotes && focusCost > 0 && profitF > 0 && netFocusGain > 0)
      ? Number((netFocusGain / focusCost).toFixed(1))
      : 0;
    const craftsPer10k = focusCost > 0 ? Math.floor(10000 / focusCost) : 0;
    const daily10kProfit = (hasAllQuotes && profitF > 0 && craftsPer10k > 0) ? (profitF * craftsPer10k) : 0;

    return {
      ...item,
      rawPick,
      prevPick,
      sellPick,
      hasAllQuotes,
      rawInputCost,
      stationFee,
      focusCost,
      unitCostNf,
      unitCostF,
      activeCost,
      netRev,
      effectiveTaxPct,
      profitNf,
      profitF,
      activeProfit,
      activeRoi,
      silverPerFocus,
      craftsPer10k,
      daily10kProfit,
      rrrActive: refiningUseFocus.value ? rrrF : rrrNf,
    };
  };

  const evaluatedRefiningList = computed(() => (refiningItems.value || []).map(computeRefiningMetrics));

  const refiningProfitableCount = computed(() =>
    evaluatedRefiningList.value.filter(r => r.hasAllQuotes && r.activeProfit > 0).length
  );

  const refiningNoFocusProfitableCount = computed(() =>
    evaluatedRefiningList.value.filter(r => r.hasAllQuotes && r.profitNf > 0).length
  );

  const refiningTopFocusItem = computed(() => {
    let best = null;
    for (const r of evaluatedRefiningList.value) {
      if (!r.hasAllQuotes || r.silverPerFocus <= 0) continue;
      if (!best || r.silverPerFocus > best.silverPerFocus) best = r;
    }
    return best;
  });

  const refiningTop10kItem = computed(() => {
    let best = null;
    for (const r of evaluatedRefiningList.value) {
      if (!r.hasAllQuotes || r.daily10kProfit <= 0) continue;
      if (!best || r.daily10kProfit > best.daily10kProfit) best = r;
    }
    return best;
  });

  const toggleRefiningMajorTier = (t) => {
    const idx = refiningMajorTiers.value.indexOf(t);
    if (idx > -1) refiningMajorTiers.value.splice(idx, 1);
    else refiningMajorTiers.value.push(t);
  };

  const toggleRefiningEnchant = (e) => {
    const idx = refiningEnchants.value.indexOf(e);
    if (idx > -1) refiningEnchants.value.splice(idx, 1);
    else refiningEnchants.value.push(e);
  };

  const filteredRefiningList = computed(() => {
    let list = evaluatedRefiningList.value;
    if (refiningFamily.value !== 'all') {
      list = list.filter(r => r.family === refiningFamily.value);
    }
    if (refiningMajorTiers.value.length > 0) {
      list = list.filter(r => refiningMajorTiers.value.includes(String(r.base_tier)));
    }
    if (refiningEnchants.value.length > 0) {
      list = list.filter(r => refiningEnchants.value.includes(String(r.enchant)));
    }
    if (refiningOnlyProfitable.value) {
      list = list.filter(r => r.hasAllQuotes && r.activeProfit > 0);
    }
    const q = refiningSearch.value.trim().toLowerCase();
    if (q) {
      list = list.filter(r =>
        (r.name && r.name.toLowerCase().includes(q)) ||
        (r.raw_name && r.raw_name.toLowerCase().includes(q)) ||
        (r.bonus_city_zh && r.bonus_city_zh.toLowerCase().includes(q)) ||
        (r.tier && r.tier.includes(q))
      );
    }

    return [...list].sort((a, b) => {
      if (a.hasAllQuotes !== b.hasAllQuotes) return b.hasAllQuotes ? 1 : -1;
      if (refiningSortBy.value === 'silver_per_focus_desc') return b.silverPerFocus - a.silverPerFocus;
      if (refiningSortBy.value === 'daily_10k_desc') return b.daily10kProfit - a.daily10kProfit;
      if (refiningSortBy.value === 'profit_desc') return b.activeProfit - a.activeProfit;
      if (refiningSortBy.value === 'roi_desc') return b.activeRoi - a.activeRoi;
      if (refiningSortBy.value === 'profit_nf_desc') return b.profitNf - a.profitNf;
      return b.silverPerFocus - a.silverPerFocus;
    });
  });

  // 精煉循環批量模擬器
  const getRefiningSimQty = (item) => {
    if (!item) return 100;
    const saved = refiningSimQtyMap.value[item.id];
    if (saved !== undefined && saved > 0) return saved;
    return refiningUseFocus.value && item.craftsPer10k > 0 ? item.craftsPer10k : 100;
  };

  const setRefiningSimQty = (item, qty) => {
    if (!item) return;
    refiningSimQtyMap.value = {
      ...refiningSimQtyMap.value,
      [item.id]: Math.max(1, parseInt(qty, 10) || 1),
    };
  };

  const getRefiningBatchSimulation = (item) => {
    const qty = getRefiningSimQty(item);
    const rrr = item.rrrActive || 0.3671;
    const rawBuyQty = calcExactRecycledBuyQty(item.raw_qty, qty, rrr);
    const prevBuyQty = calcExactRecycledBuyQty(item.prev_qty, qty, rrr);
    const rawGross = item.raw_qty * qty;
    const prevGross = item.prev_qty * qty;
    const rawBudget = rawBuyQty * (item.rawPick?.price || 0);
    const prevBudget = prevBuyQty * (item.prevPick?.price || 0);
    const totalStationFee = (item.stationFee || 0) * qty;
    const totalBudget = rawBudget + prevBudget + totalStationFee;
    const totalRevenue = (item.netRev || 0) * qty;
    const totalProfit = totalRevenue - totalBudget;
    const totalFocus = refiningUseFocus.value ? ((item.focusCost || 0) * qty) : 0;
    return {
      qty,
      rrrPct: (rrr * 100).toFixed(1),
      rawBuyQty,
      prevBuyQty,
      rawGross,
      prevGross,
      rawReturned: Math.max(0, rawGross - rawBuyQty),
      prevReturned: Math.max(0, prevGross - prevBuyQty),
      rawBudget,
      prevBudget,
      totalStationFee,
      totalBudget,
      totalRevenue,
      totalProfit,
      totalFocus,
    };
  };

  const toggleExpandRefining = (id) => {
    expandedRefiningId.value = expandedRefiningId.value === id ? null : id;
  };

  const copyRefiningPlan = (item) => {
    const sim = getRefiningBatchSimulation(item);
    const lines = [
      `【精煉作戰清單】${item.name} × ${sim.qty} 件 (${item.bonus_city_short}精煉 / ${refiningUseFocus.value ? '下專注' : '無專注'} RRR ${sim.rrrPct}%)`,
      `1. 原材：T${item.tier} ${item.raw_name} × ${formatNumber(sim.rawBuyQty)} 顆 (${item.rawPick.cityShort} @ ${formatNumber(item.rawPick.price)} = ${formatNumber(sim.rawBudget)} 銀)`,
      `2. 下階材：T${item.prev_tier} ${item.refined_name} × ${formatNumber(sim.prevBuyQty)} 份 (${item.prevPick.cityShort} @ ${formatNumber(item.prevPick.price)} = ${formatNumber(sim.prevBudget)} 銀)`,
      `3. 工坊稅：${formatNumber(sim.totalStationFee)} 銀｜專注耗用：${formatNumber(sim.totalFocus)} 點`,
      `4. 出貨：${item.sellPick.cityShort} @ ${formatNumber(item.sellPick.price)} (${item.effectiveTaxPct === 0 ? '免稅 0%' : `稅 ${item.effectiveTaxPct}%`}) → 預估總淨利 ${sim.totalProfit >= 0 ? '+' : ''}${formatNumber(sim.totalProfit)} 銀`,
    ];
    copyTextWithFeedback(lines.join('\n'), '已複製精煉採購清單');
  };

  const recordRefiningToLedger = async (item) => {
    const sim = getRefiningBatchSimulation(item);
    if (sim.qty <= 0 || !item.hasAllQuotes) return;
    const today = new Date().toISOString().split('T')[0];
    try {
      await apiAddLedger({
        date: today,
        type: '支出',
        tier: `T${item.tier}`,
        name: `[精煉採購] ${item.name} 原料+稅`,
        quality: '一般',
        qty: 1,
        price: sim.totalBudget,
        fee: 0,
        sell_mode: 'none',
      });
      const grossRev = (item.sellPick.price || 0) * sim.qty;
      const taxFee = Math.max(0, grossRev - sim.totalRevenue);
      await apiAddLedger({
        date: today,
        type: '收入',
        tier: `T${item.tier}`,
        name: `[精煉出貨] ${item.name} (${item.sellPick.cityShort})`,
        quality: '一般',
        qty: sim.qty,
        price: item.sellPick.price || 0,
        fee: taxFee,
        sell_mode: Number(item.effectiveTaxPct) === 0 ? 'none' : (Number(item.effectiveTaxPct) >= 5 ? 'order' : 'instant'),
      });
      if (ledger && ledger.loadLedgerData) await ledger.loadLedgerData();
      copyTextWithFeedback(`已寫入 ${item.name} ×${sim.qty} 精煉收支至記帳本`, '記帳成功');
    } catch (e) {
      alert('寫入記帳本失敗: ' + e.message);
    }
  };

  const loadRefiningData = async () => {
    try {
      const res = await apiGetRefining();
      if (!res.ok) return;
      const data = await res.json();
      if (data.refining) refiningItems.value = data.refining;
      if (data.refining_resources) refiningResources.value = data.refining_resources;
    } catch (e) {
      console.warn('載入精煉資料失敗:', e);
    }
  };

  const refreshRefining = async () => {
    if (isRefreshingRefining.value) return;
    isRefreshingRefining.value = true;
    refiningRefreshMsg.value = '正在抓取 95 款原材／T3／石磚六城最新報價...';
    try {
      const res = await apiRefreshRefining();
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.success) {
        if (data.refining) refiningItems.value = data.refining;
        if (data.refining_resources) refiningResources.value = data.refining_resources;
        refiningRefreshMsg.value = `更新完成 (${data.count || 85} 條精煉路線，耗時 ${data.elapsed}s)`;
        copyTextWithFeedback(`精煉原材與 85 條路線行情已更新 (${data.elapsed}s)`, '精煉行情已同步');
      } else {
        refiningRefreshMsg.value = data.error || '更新失敗';
      }
    } catch (e) {
      console.error('刷新精煉行情失敗:', e);
      refiningRefreshMsg.value = '連線異常，請稍後重試';
    } finally {
      isRefreshingRefining.value = false;
      setTimeout(() => { refiningRefreshMsg.value = ''; }, 4000);
    }
  };

  // 全城查價網：原始採集材 & T3 篩選與手動鎖價
  const filteredPriceCheckerRawResources = computed(() => {
    let list = refiningResources.value || [];
    if (priceCheckerTier.value !== 'all') {
      list = list.filter(r => String(r.base_tier) === String(priceCheckerTier.value));
    }
    const q = priceCheckerSearch.value.trim().toLowerCase();
    if (q) {
      list = list.filter(r =>
        (r.name && r.name.toLowerCase().includes(q)) ||
        (r.api_id && r.api_id.toLowerCase().includes(q)) ||
        (r.origin_short && r.origin_short.toLowerCase().includes(q))
      );
    }
    return list;
  });

  const startEditRefResPrice = (resItem, city) => {
    if (!resItem || !city) return;
    editingRefResKey.value = `${resItem.api_id}_${city}`;
    const cInfo = (resItem.city_prices || {})[city] || {};
    editingRefResPrice.value = cInfo.sell_min > 0 ? cInfo.sell_min : null;
  };

  const cancelEditRefResPrice = () => {
    editingRefResKey.value = null;
    editingRefResPrice.value = null;
  };

  const saveManualRefResPrice = async (resItem, city, clearManual = false) => {
    if (!resItem || !city || isSavingManualRefRes.value) return;
    const priceVal = clearManual ? 0 : Math.round(Number(editingRefResPrice.value || 0));
    if (!clearManual && priceVal <= 0) return;
    isSavingManualRefRes.value = true;
    try {
      const res = await apiSaveManualRefiningPrice({
        api_id: resItem.api_id,
        city,
        price: priceVal,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.success) {
        if (data.refining_resources) refiningResources.value = data.refining_resources;
        if (data.refining) refiningItems.value = data.refining;
        cancelEditRefResPrice();
        copyTextWithFeedback(
          clearManual ? `已清除 ${resItem.name} 手動價` : `${resItem.name} (${REFINING_CITY_SHORT[city] || city}) 已鎖定 ${formatNumber(priceVal)}`,
          '原材報價已同步精煉表'
        );
      }
    } catch (e) {
      alert('儲存原材報價失敗: ' + e.message);
    } finally {
      isSavingManualRefRes.value = false;
    }
  };

  return {
    REFINING_FAMILIES,
    REFINING_CITY_SHORT,
    refiningCurrentRrrNf,
    refiningCurrentRrrF,
    getRefiningSpec,
    setRefiningSpec,
    setRefiningFamilyAllMax,
    getRefiningFamilyTotalSpec,
    refiningTotalSpecAll,
    setAllRefiningSpecs,
    getRefiningTierFce,
    getRefiningTierFocusPreview,
    toggleRefiningMajorTier,
    toggleRefiningEnchant,
    evaluatedRefiningList,
    filteredRefiningList,
    refiningProfitableCount,
    refiningNoFocusProfitableCount,
    refiningTopFocusItem,
    refiningTop10kItem,
    getRefiningSimQty,
    setRefiningSimQty,
    getRefiningBatchSimulation,
    toggleExpandRefining,
    copyRefiningPlan,
    recordRefiningToLedger,
    loadRefiningData,
    refreshRefining,
    filteredPriceCheckerRawResources,
    startEditRefResPrice,
    cancelEditRefResPrice,
    saveManualRefResPrice,
    editingRefiningEmvId,
    editingRefiningEmvPrice,
    startEditRefiningEmv,
    cancelEditRefiningEmv,
    saveCustomRefiningEmv,
  };
}
