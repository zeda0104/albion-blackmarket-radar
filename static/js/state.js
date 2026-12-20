// 全域響應式狀態初始化與 localStorage 持久化同步
import { safeParseJSON, safeParseLocalStorage } from './utils.js?v=20261220b';

const defaultDailyQuests = [
  { id: 'scan', icon: '🔄', title: '【市場行情掃描】更新 AODP 實時行情', desc: '確保資料新鮮度，點擊「更新黑市行情」抓取最新六大城原物料與黑市買單。', done: false, action: 'scan' },
  { id: 'laborer', icon: '🏰', title: '【工人產出收割】收割島嶼工人原料', desc: '收取工人返還的精煉皮革、木板與金屬條，存入倉庫抵扣今日原料成本。', done: false },
  { id: 'focus', icon: '🔥', title: '【專注點滿額燃燒】下在專注效率最高品項', desc: '專注點每日恢復 10,000，按「專注效率」排序，集中投在回報率最高之單品。', done: false, action: 'focus' },
  { id: 'select', icon: '🎯', title: '【高投報選品備料】挑選當前資金最適批量商品', desc: '根據當前資金規模與黑市深度，挑選高周轉、低風險裝備加入批量清單。', done: false, action: 'radar' },
  { id: 'craft', icon: '🥣', title: '【工坊極限製造】吃海怪沙拉 + 攜帶日誌', desc: '在對應加成工坊製造，享受 24.8%~47.9% 材料返還，海怪沙拉增加高品質擲骰。', done: false },
  { id: 'sell', icon: '💰', title: '【黑市出貨記帳】完成出貨並核算當日利潤', desc: '將裝備送至黑市出貨，點擊「⚡ 記錄此售單」或批量結算，累積淨利奔向猛獁！', done: false, action: 'ledger' },
];

export function createCoreState() {
  const { ref, watch } = window.Vue;

  const currentTab = ref('radar');
  const sidebarCollapsed = ref(localStorage.getItem('albion_sidebar_collapsed') === 'true');
  const mobileSidebarOpen = ref(false);
  const isLoadingRadar = ref(true);
  const isScanning = ref(false);
  const scanProgressMsg = ref('');
  const lastScanTime = ref(null);
  const serverKey = ref('east');

  const equipments = ref([]);
  const savedMaterialsCache = localStorage.getItem('albion_materials_cache');
  const materials = ref(safeParseJSON(savedMaterialsCache, []));
  const artifacts = ref(safeParseLocalStorage('albion_artifacts_cache', []));
  const enchantMats = ref([]);
  const isRefreshingMaterials = ref(false);
  const materialsRefreshMsg = ref('');
  const isRefreshingArtifacts = ref(false);
  const artifactsRefreshMsg = ref('');

  // 全城查價網狀態
  const priceCheckerTab = ref('refined'); // 'refined' | 'artifacts' | 'enchant' | 'roadmap'
  const priceCheckerSearch = ref('');
  const priceCheckerTier = ref('all');
  const priceCheckerArtTier = ref('all');
  const priceCheckerWorkshop = ref('all');
  const priceCheckerPage = ref(1);
  const editingArtKey = ref(null);
  const editingArtPrice = ref(null);
  const isSavingManualArt = ref(false);

  const editingMatKey = ref(null);
  const editingMatPrice = ref(null);
  const isSavingManualMat = ref(false);

  const ledgerRecords = ref([]);
  const ledgerSummary = ref({ total_income: 0, total_expense: 0, net_profit: 0 });

  const selectedWorkshop = ref('all');
  const selectedTier = ref('all');
  const selectedMajorTier = ref('all');
  const selectedEnchant = ref('all');
  const artifactFilter = ref('all'); // 'all' | 'non_artifact' | 'artifact' | 'rune' | 'soul' | 'relic'

  const selectedWorkshops = ref([]);
  const selectedMajorTiers = ref([]);
  const selectedEnchants = ref([]);

  const runePrices = ref({
    T4: { api_buy: 13, api_sell: 15, effective_price: 13 },
    T5: { api_buy: 48, api_sell: 74, effective_price: 48 },
    T6: { api_buy: 308, api_sell: 385, effective_price: 308 },
    T7: { api_buy: 1500, api_sell: 1900, effective_price: 1500 },
    T8: { api_buy: 6000, api_sell: 7500, effective_price: 6000 },
  });
  const customRunePrices = ref(safeParseLocalStorage('albion_custom_rune_prices', { T4: null, T5: null, T6: null, T7: null, T8: null }));

  const searchQuery = ref('');
  const profitFilter = ref('profitable');
  const validSortBys = ['batch_profit_desc', 'potential_desc', 'profit_desc', 'roi_desc', 'focus_efficiency_desc'];
  const savedSortBy = localStorage.getItem('albion_sort_by');
  const sortBy = ref(validSortBys.includes(savedSortBy) ? savedSortBy : 'batch_profit_desc');
  const isVolumeOnly = ref(false);
  const tableDensity = ref(localStorage.getItem('albion_table_density') || 'compact');

  const sellMode = ref('order');
  const instantTaxPct = ref(parseFloat(localStorage.getItem('albion_instant_tax_pct') || '4.0'));
  const orderFeePct = ref(parseFloat(localStorage.getItem('albion_order_fee_pct') || '2.5'));
  const journalSubsidyMode = ref(localStorage.getItem('albion_journal_subsidy_mode') || 'laborer');
  const batchDeductLaborer = ref(localStorage.getItem('albion_batch_deduct_laborer') !== 'false');

  const safeBatchPct = ref(parseFloat(localStorage.getItem('albion_safe_batch_pct') || '0.15'));
  const safeBatchCap = ref(parseInt(localStorage.getItem('albion_safe_batch_cap') || '50'));
  const royalBatchQty = ref(parseInt(localStorage.getItem('albion_royal_batch_qty') || '100'));
  const bubbleThreshold = ref(parseFloat(localStorage.getItem('albion_bubble_threshold') || '0.35'));
  const bubbleThresholdPct = ref(Math.round(bubbleThreshold.value * 100));
  const copiedTip = ref('');

  const userBaseCapital = ref(parseInt(localStorage.getItem('albion_base_capital') || '20000000'));
  let savedMammothTarget = parseInt(localStorage.getItem('albion_mammoth_target') || '360000000');
  if (savedMammothTarget === 200000000) {
    savedMammothTarget = 360000000;
    localStorage.setItem('albion_mammoth_target', '360000000');
  }
  const mammothTarget = ref(savedMammothTarget);

  const savedDq = localStorage.getItem('albion_daily_quests');
  let initialDq = defaultDailyQuests;
  if (savedDq) {
    try {
      const parsed = JSON.parse(savedDq);
      if (Array.isArray(parsed) && parsed.some(q => q.title && (q.title.includes('馬鈴薯') || q.desc.includes('20M')))) {
        console.log('[系統] 升級日常作戰任務為全階段通用體系');
        initialDq = defaultDailyQuests;
        localStorage.setItem('albion_daily_quests', JSON.stringify(defaultDailyQuests));
      } else {
        initialDq = parsed;
      }
    } catch (e) {}
  }
  const dailyQuests = ref(initialDq);
  const activeStageFilter = ref(0);

  const qualityBenchmark = ref('history_7d');
  const costMode = ref(localStorage.getItem('albion_cost_mode') || 'no_focus');

  const innerSpec = ref(parseInt(localStorage.getItem('albion_inner_spec') || '100'));
  const outerSpec = ref(parseInt(localStorage.getItem('albion_outer_spec') || '100'));
  const foodType = ref(localStorage.getItem('albion_food_type') || 'kraken');

  const equipmentDefinitions = ref([]);
  const itemSpecs = ref(safeParseLocalStorage('albion_item_specs', {}));
  const masterySpecs = ref(safeParseLocalStorage('albion_mastery_specs', {}));
  const specsWorkshop = ref('all');
  const specsSubTab = ref('crafting'); // 'crafting' | 'refining'
  const specsArtifactFilter = ref('all'); // 'all' | 'non_artifact' | 'artifact' | 'rune' | 'soul' | 'relic' | 'avalon'
  const specsSearchQuery = ref('');
  const expandedSpecGroups = ref([]);
  const onlyNotMaxSpecs = ref(false);

  const expandedIds = ref([]);
  const currentPage = ref(1);
  const pageSize = ref(parseInt(localStorage.getItem('albion_page_size') || '40'));
  const radarPageInput = ref(1);

  const dailyBonus1 = ref(safeParseLocalStorage('albion_daily_bonus1', { enabled: false, cat: 'all', rate: 10 }));
  const dailyBonus2 = ref(safeParseLocalStorage('albion_daily_bonus2', { enabled: false, cat: 'all', rate: 20 }));
  const onlyDailyBonus = ref(localStorage.getItem('albion_only_daily_bonus') === 'true');

  const enableStationFee = ref(localStorage.getItem('albion_enable_station_fee') !== 'false');
  const stationFeeRate = ref(parseFloat(localStorage.getItem('albion_station_fee_rate') || '4500'));

  const batchList = ref(safeParseLocalStorage('albion_batch_list', []));
  const batchSourceMode = ref('buy');
  const marketDepthMap = ref({});
  const isFetchingDepth = ref(false);
  const enableMarketDepth = ref(true);
  const lastDepthFetchTime = ref(null);
  const showDepthModal = ref(false);
  const selectedDepthMat = ref(null);
  const onlyCraftable = ref(true);

  const showSettingsModal = ref(false);
  const showGlossaryModal = ref(false);
  const activeGlossaryKey = ref(null);
  const showBackupModal = ref(false);
  const ledgerFormError = ref('');
  const settingsForm = ref({
    server: 'east',
    rrrNoFocusPct: 15.2,
    rrrFocusPct: 47.9,
    taxPct: 4.0,
  });

  const newRecord = ref({
    date: new Date().toISOString().split('T')[0],
    type: '收入',
    sell_mode: sellMode.value === 'order' ? 'order' : 'instant',
    tier: 'T5.0',
    name: '',
    quality: '一般',
    qty: 1,
    price: 0,
    fee: 0,
  });

  const selectedRoyalCity = ref('all');
  const validRoyalSortBys = ['royal_safe_batch_desc', 'royal_batch_profit_desc', 'royal_potential_desc', 'royal_profit_desc', 'royal_roi_desc', 'royal_focus_eff_desc'];
  const savedRoyalSortBy = localStorage.getItem('albion_royal_sort_by');
  const royalSortBy = ref(validRoyalSortBys.includes(savedRoyalSortBy) ? savedRoyalSortBy : 'royal_safe_batch_desc');
  const royalProfitFilter = ref('profitable');
  const royalSearchQuery = ref('');
  const royalSelectedTier = ref('all');
  const royalSelectedMajorTier = ref('all');
  const royalSelectedEnchant = ref('all');
  const royalSelectedWorkshop = ref('all');

  const royalSelectedWorkshops = ref([]);
  const royalSelectedMajorTiers = ref([]);
  const royalSelectedEnchants = ref([]);
  const royalArtifactFilter = ref('all'); // 'all' | 'non_artifact' | 'artifact' | 'rune' | 'soul' | 'relic'
  const royalOnlyCraftable = ref(true);
  const royalCurrentPage = ref(1);
  const royalPageSize = ref(parseInt(localStorage.getItem('albion_royal_page_size') || '40'));
  const royalPageInput = ref(1);

  // 皇家製造銷售渠道（黑市出貨 vs 預估市價幾幾折批發賣出）
  const royalSellChannel = ref(localStorage.getItem('albion_royal_sell_channel') || 'black_market');
  const royalEmvDiscountPct = ref(parseFloat(localStorage.getItem('albion_royal_emv_discount_pct') || '80'));
  const royalEmvTaxPct = ref(parseFloat(localStorage.getItem('albion_royal_emv_tax_pct') || '0'));
  const customEmvPrices = ref(safeParseLocalStorage('albion_custom_emv_prices', {}));
  const editingEmvId = ref(null);
  const editingEmvPrice = ref(null);

  // ⚒️ 資源精煉模組狀態
  const refiningItems = ref([]);
  const refiningResources = ref([]);
  const isRefreshingRefining = ref(false);
  const refiningRefreshMsg = ref('');
  const refiningFamily = ref('all');
  const refiningMajorTiers = ref([]);
  const refiningEnchants = ref([]);
  const refiningSearch = ref('');
  const refiningUseFocus = ref(localStorage.getItem('albion_refining_use_focus') !== 'false');
  const refiningBuyMode = ref(localStorage.getItem('albion_refining_buy_mode') || 'bonus_city'); // 'bonus_city' | 'cheapest_royal'
  const refiningSellTarget = ref(localStorage.getItem('albion_refining_sell_target') || 'bonus_city'); // 'bonus_city' | 'best_city' | 'emv_trade' | 'Caerleon' | ...
  const _savedRefEmvOff = localStorage.getItem('albion_refining_emv_discount_off_pct');
  const refiningEmvDiscountOffPct = ref(_savedRefEmvOff !== null && !Number.isNaN(parseFloat(_savedRefEmvOff)) ? parseFloat(_savedRefEmvOff) : 5);
  const refiningDailyBonus = ref(parseFloat(localStorage.getItem('albion_refining_daily_bonus') || '0'));
  const refiningTaxPct = ref(parseFloat(localStorage.getItem('albion_refining_tax_pct') || '6.5'));
  const refiningStationFee = ref(parseFloat(localStorage.getItem('albion_refining_station_fee') || '400'));
  const refiningSortBy = ref(localStorage.getItem('albion_refining_sort_by') || 'silver_per_focus_desc');
  const refiningOnlyProfitable = ref(localStorage.getItem('albion_refining_only_profitable') !== 'false');
  const refiningSpecs = ref(safeParseLocalStorage('albion_refining_specs', {
    PLANKS: { 4: 100, 5: 100, 6: 100, 7: 100, 8: 100 },
    LEATHER: { 4: 100, 5: 100, 6: 100, 7: 100, 8: 100 },
    CLOTH: { 4: 100, 5: 100, 6: 100, 7: 100, 8: 100 },
    METALBAR: { 4: 100, 5: 100, 6: 100, 7: 100, 8: 100 },
    STONEBLOCK: { 4: 100, 5: 100, 6: 100, 7: 100, 8: 100 },
  }));
  const showRefiningSpecsPanel = ref(false);
  const expandedRefiningId = ref(null);
  const refiningSimQtyMap = ref({});
  const editingRefResKey = ref(null);
  const editingRefResPrice = ref(null);
  const isSavingManualRefRes = ref(false);

  const copyTextWithFeedback = (text, label = '已複製') => {
    if (!text && text !== 0) return;
    if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      navigator.clipboard.writeText(String(text)).then(() => {
        copiedTip.value = `${label}: ${text}`;
        setTimeout(() => { copiedTip.value = ''; }, 2500);
      }).catch(() => {
        copiedTip.value = `${label}: ${text}`;
        setTimeout(() => { copiedTip.value = ''; }, 2500);
      });
    } else {
      copiedTip.value = `${label}: ${text}`;
      setTimeout(() => { copiedTip.value = ''; }, 2500);
    }
  };

  // localStorage 持久化監聽
  watch(sortBy, (val) => localStorage.setItem('albion_sort_by', val));
  watch(royalBatchQty, (val) => localStorage.setItem('albion_royal_batch_qty', (val || 100).toString()));
  watch(safeBatchPct, (val) => localStorage.setItem('albion_safe_batch_pct', val.toString()));
  watch(safeBatchCap, (val) => localStorage.setItem('albion_safe_batch_cap', val.toString()));
  watch(bubbleThreshold, (val) => {
    bubbleThresholdPct.value = Math.round(val * 100);
    localStorage.setItem('albion_bubble_threshold', val.toString());
  });
  watch(bubbleThresholdPct, (val) => {
    bubbleThreshold.value = (val || 35) / 100.0;
  });
  watch(dailyQuests, (newVal) => {
    localStorage.setItem('albion_daily_quests', JSON.stringify(newVal));
  }, { deep: true });
  watch(sellMode, (val) => localStorage.setItem('albion_sell_mode', val));
  watch(instantTaxPct, (val) => localStorage.setItem('albion_instant_tax_pct', val.toString()));
  watch(orderFeePct, (val) => localStorage.setItem('albion_order_fee_pct', val.toString()));
  watch(journalSubsidyMode, (val) => localStorage.setItem('albion_journal_subsidy_mode', val));
  watch(batchDeductLaborer, (val) => localStorage.setItem('albion_batch_deduct_laborer', val.toString()));
  watch(qualityBenchmark, (val) => localStorage.setItem('albion_quality_benchmark', val));
  watch(costMode, (val) => localStorage.setItem('albion_cost_mode', val));
  watch(dailyBonus1, (val) => localStorage.setItem('albion_daily_bonus1', JSON.stringify(val)), { deep: true });
  watch(dailyBonus2, (val) => localStorage.setItem('albion_daily_bonus2', JSON.stringify(val)), { deep: true });
  watch(onlyDailyBonus, (val) => localStorage.setItem('albion_only_daily_bonus', val.toString()));
  watch(enableStationFee, (val) => localStorage.setItem('albion_enable_station_fee', val.toString()));
  watch(stationFeeRate, (val) => localStorage.setItem('albion_station_fee_rate', val.toString()));
  watch(batchList, (val) => localStorage.setItem('albion_batch_list', JSON.stringify(val)), { deep: true });
  watch(royalSortBy, (val) => localStorage.setItem('albion_royal_sort_by', val));
  watch(sidebarCollapsed, (val) => localStorage.setItem('albion_sidebar_collapsed', val ? 'true' : 'false'));
  watch(royalSellChannel, (val) => localStorage.setItem('albion_royal_sell_channel', val));
  watch(royalEmvDiscountPct, (val) => localStorage.setItem('albion_royal_emv_discount_pct', String(val || 80)));
  watch(royalEmvTaxPct, (val) => localStorage.setItem('albion_royal_emv_tax_pct', String(val ?? 0)));
  watch(customEmvPrices, (val) => localStorage.setItem('albion_custom_emv_prices', JSON.stringify(val || {})), { deep: true });
  watch(refiningUseFocus, (val) => localStorage.setItem('albion_refining_use_focus', val ? 'true' : 'false'));
  watch(refiningBuyMode, (val) => localStorage.setItem('albion_refining_buy_mode', val));
  watch(refiningSellTarget, (val) => localStorage.setItem('albion_refining_sell_target', val));
  watch(refiningEmvDiscountOffPct, (val) => localStorage.setItem('albion_refining_emv_discount_off_pct', String(val ?? 5)));
  watch(refiningDailyBonus, (val) => localStorage.setItem('albion_refining_daily_bonus', String(val || 0)));
  watch(refiningTaxPct, (val) => localStorage.setItem('albion_refining_tax_pct', String(val ?? 6.5)));
  watch(refiningStationFee, (val) => localStorage.setItem('albion_refining_station_fee', String(val ?? 400)));
  watch(refiningSortBy, (val) => localStorage.setItem('albion_refining_sort_by', val));
  watch(refiningOnlyProfitable, (val) => localStorage.setItem('albion_refining_only_profitable', val ? 'true' : 'false'));
  watch([priceCheckerTab, priceCheckerSearch, priceCheckerTier, priceCheckerArtTier, priceCheckerWorkshop], () => {
    priceCheckerPage.value = 1;
  });
  watch(tableDensity, (val) => localStorage.setItem('albion_table_density', val));
  watch(pageSize, (val) => {
    localStorage.setItem('albion_page_size', String(val || 40));
    currentPage.value = 1;
    radarPageInput.value = 1;
  });
  watch(royalPageSize, (val) => {
    localStorage.setItem('albion_royal_page_size', String(val || 40));
    royalCurrentPage.value = 1;
    royalPageInput.value = 1;
  });
  watch(
    [onlyCraftable, profitFilter, isVolumeOnly, selectedWorkshops, selectedMajorTiers, selectedEnchants, selectedTier, artifactFilter, searchQuery, sortBy, costMode, sellMode, qualityBenchmark, onlyDailyBonus],
    () => {
      currentPage.value = 1;
      radarPageInput.value = 1;
    },
    { deep: true }
  );
  watch(
    [royalOnlyCraftable, royalProfitFilter, selectedRoyalCity, royalSelectedWorkshops, royalSelectedMajorTiers, royalSelectedEnchants, royalSelectedTier, royalArtifactFilter, royalSellChannel, royalEmvDiscountPct, royalEmvTaxPct, royalSearchQuery, royalSortBy, costMode, sellMode, qualityBenchmark],
    () => {
      royalCurrentPage.value = 1;
      royalPageInput.value = 1;
    },
    { deep: true }
  );

  return {
    currentTab,
    sidebarCollapsed,
    mobileSidebarOpen,
    isLoadingRadar,
    isScanning,
    scanProgressMsg,
    lastScanTime,
    serverKey,
    equipments,
    savedMaterialsCache,
    materials,
    artifacts,
    enchantMats,
    isRefreshingMaterials,
    materialsRefreshMsg,
    isRefreshingArtifacts,
    artifactsRefreshMsg,
    priceCheckerTab,
    priceCheckerSearch,
    priceCheckerTier,
    priceCheckerArtTier,
    priceCheckerWorkshop,
    priceCheckerPage,
    editingArtKey,
    editingArtPrice,
    isSavingManualArt,
    editingMatKey,
    editingMatPrice,
    isSavingManualMat,
    ledgerRecords,
    ledgerSummary,
    selectedWorkshop,
    selectedTier,
    selectedMajorTier,
    selectedEnchant,
    artifactFilter,
    selectedWorkshops,
    selectedMajorTiers,
    selectedEnchants,
    runePrices,
    customRunePrices,
    searchQuery,
    profitFilter,
    sortBy,
    isVolumeOnly,
    tableDensity,
    sellMode,
    instantTaxPct,
    orderFeePct,
    journalSubsidyMode,
    batchDeductLaborer,
    safeBatchPct,
    safeBatchCap,
    royalBatchQty,
    bubbleThreshold,
    bubbleThresholdPct,
    copiedTip,
    userBaseCapital,
    mammothTarget,
    dailyQuests,
    activeStageFilter,
    qualityBenchmark,
    costMode,
    innerSpec,
    outerSpec,
    foodType,
    equipmentDefinitions,
    itemSpecs,
    masterySpecs,
    specsWorkshop,
    specsSubTab,
    specsArtifactFilter,
    specsSearchQuery,
    expandedSpecGroups,
    onlyNotMaxSpecs,
    expandedIds,
    currentPage,
    pageSize,
    radarPageInput,
    dailyBonus1,
    dailyBonus2,
    onlyDailyBonus,
    enableStationFee,
    stationFeeRate,
    batchList,
    batchSourceMode,
    marketDepthMap,
    isFetchingDepth,
    enableMarketDepth,
    lastDepthFetchTime,
    showDepthModal,
    selectedDepthMat,
    onlyCraftable,
    showSettingsModal,
    showGlossaryModal,
    activeGlossaryKey,
    showBackupModal,
    ledgerFormError,
    settingsForm,
    newRecord,
    selectedRoyalCity,
    royalSortBy,
    royalProfitFilter,
    royalSearchQuery,
    royalSelectedTier,
    royalSelectedMajorTier,
    royalSelectedEnchant,
    royalSelectedWorkshop,
    royalSelectedWorkshops,
    royalSelectedMajorTiers,
    royalSelectedEnchants,
    royalArtifactFilter,
    royalOnlyCraftable,
    royalCurrentPage,
    royalPageSize,
    royalPageInput,
    royalSellChannel,
    royalEmvDiscountPct,
    royalEmvTaxPct,
    customEmvPrices,
    editingEmvId,
    editingEmvPrice,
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
    copyTextWithFeedback,
  };
}
