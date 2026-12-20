// 純工具函式與業務常數（無狀態、無外部依賴）

export const workshopOptions = [
  { label: '🏹 獵人小屋', value: '獵人小屋' },
  { label: '🔮 法師之塔', value: '法師之塔' },
  { label: '⚔️ 戰士鐵匠鋪', value: '戰士鐵匠鋪' },
  { label: '🎒 冒險者配件', value: '工匠' },
];

export const tierOptions = [
  '4.0', '4.1', '4.2', '4.3',
  '5.0', '5.1', '5.2', '5.3',
  '6.0', '6.1', '6.2', '6.3',
  '7.0', '7.1', '7.2', '7.3',
  '8.0', '8.1', '8.2', '8.3',
];

export const allTiers = [
  'T4.0', 'T4.1', 'T4.2', 'T4.3',
  'T5.0', 'T5.1', 'T5.2', 'T5.3',
  'T6.0', 'T6.1', 'T6.2', 'T6.3',
  'T7.0', 'T7.1', 'T7.2', 'T7.3',
  'T8.0', 'T8.1', 'T8.2', 'T8.3', 'T8.4',
];

export const royalCityOptions = [
  { id: 'all', name: '全部城市', icon: '🌐', color: 'gray' },
  { id: 'Fort Sterling', name: '白城 Fort Sterling', icon: '🏰', subcats: '鎚 / 長矛 / 神聖杖 / 板頭 / 布袍 (+15%)', color: 'sky' },
  { id: 'Lymhurst', name: '綠城 Lymhurst', icon: '🌲', subcats: '弓箭 / 劍 / 祕術杖 / 皮兜帽 / 皮鞋 (+15%)', color: 'emerald' },
  { id: 'Bridgewatch', name: '黃城 Bridgewatch', icon: '🏜️', subcats: '十字弓 / 匕首 / 詛咒杖 / 板護甲 / 布便鞋 (+15%)', color: 'amber' },
  { id: 'Martlock', name: '藍城 Martlock', icon: '🛡️', subcats: '斧 / 鐵頭棍 / 寒冰杖 / 板長靴 / 副手 (+15%)', color: 'blue' },
  { id: 'Thetford', name: '紫城 Thetford', icon: '🔮', subcats: '錘矛 / 自然杖 / 火焰杖 / 皮外套 / 布風帽 (+15%)', color: 'purple' },
  { id: 'Brecilien', name: '迷霧城 Brecilien', icon: '🌫️', subcats: '背包 / 披風 (+15%)', color: 'teal' },
  { id: 'Caerleon', name: '紅城 Caerleon', icon: '👑', subcats: '戰拳 (無皇家加成 / 紅城基準對照)', color: 'red' },
];

export const MAT_NAME_MAP = {
  PLANKS: '木材',
  LEATHER: '皮革',
  METALBAR: '金屬條',
  CLOTH: '布料',
  STONEBLOCK: '石磚',
};

// 官方裝備製造每材料基礎專注點數表 (依等效階級 Teq = Tier + Enchantment)
export const CRAFTING_BASE_FOCUS_PER_MAT = {
  4: 53.625, 5: 93.75, 6: 164.125, 7: 287.25, 8: 502.625,
  9: 879.625, 10: 1539.375, 11: 2693.875, 12: 4714.375,
};

// 跨城材料行情時效性精算 (動態計算至幾小時前 / 幾天前)
export const formatMaterialAge = (dateStr) => {
  if (!dateStr || String(dateStr).startsWith('0001')) {
    return { badge: '無記錄', level: 'unknown', hours: 999, days: 999 };
  }
  try {
    // AODP API 回傳的是無時區後綴的 UTC 時間，需補上 'Z' 避免被瀏覽器誤判為本地時間 (UTC+8 造成 8 小時誤差)
    let normalized = String(dateStr).trim().replace(' ', 'T');
    if (!/[zZ]|[+-]\d{2}:?\d{2}$/.test(normalized)) {
      normalized += 'Z';
    }
    const dt = new Date(normalized);
    const now = Date.now();
    const diffMs = now - dt.getTime();
    if (isNaN(diffMs)) return { badge: '無記錄', level: 'unknown', hours: 999, days: 999 };
    const hours = Math.max(0, diffMs / (1000 * 3600));
    const days = Math.round(hours / 24);
    if (hours <= 1.0) {
      return { badge: '⚡ 1小時內', level: 'fresh', hours: Math.round(hours * 10) / 10, days: 0 };
    } else if (hours <= 24.0) {
      return { badge: `🕒 ${Math.round(hours)}小時前`, level: 'recent', hours: Math.round(hours), days: 0 };
    } else if (hours <= 72.0) {
      return { badge: `⚠️ ${Math.max(1, days)}天前`, level: 'stale', hours: Math.round(hours), days: Math.max(1, days) };
    } else {
      return { badge: `🚨 ${Math.max(1, days)}天前 (需更新)`, level: 'expired', hours: Math.round(hours), days: Math.max(1, days) };
    }
  } catch (e) {
    return { badge: '無記錄', level: 'unknown', hours: 999, days: 999 };
  }
};

export const formatNumber = (num) => {
  if (num === null || num === undefined || isNaN(num)) return '0';
  return Number(num).toLocaleString();
};

export const formatSignedNumber = (num) => {
  if (num === null || num === undefined || isNaN(num)) return '0';
  const n = Math.round(Number(num));
  if (n > 0) return `+${n.toLocaleString()}`;
  if (n < 0) return `-${Math.abs(n).toLocaleString()}`;
  return '0';
};

export const getProfitTextClass = (num) => {
  const n = Number(num) || 0;
  if (n > 0) return 'text-emerald-400';
  if (n < 0) return 'text-rose-400';
  return 'text-gray-400';
};

export const getProfitSubTextClass = (num) => {
  const n = Number(num) || 0;
  if (n > 0) return 'text-emerald-500';
  if (n < 0) return 'text-rose-500';
  return 'text-gray-500';
};

export const safeParseJSON = (raw, fallback) => {
  if (raw === null || raw === undefined || raw === '' || raw === 'undefined' || raw === 'null') {
    return fallback;
  }
  try {
    const parsed = JSON.parse(raw);
    return (parsed === null || parsed === undefined) ? fallback : parsed;
  } catch (e) {
    return fallback;
  }
};

export const safeParseLocalStorage = (key, fallback) => {
  try {
    return safeParseJSON(localStorage.getItem(key), fallback);
  } catch (e) {
    return fallback;
  }
};

export const formatTime = (ts) => {
  if (!ts) return '';
  return formatTaipeiDateTime(ts);
};

export const formatTaipeiDateTime = (tsOrIso) => {
  if (!tsOrIso || String(tsOrIso).startsWith('0001')) return '';
  try {
    let dt;
    if (typeof tsOrIso === 'number') {
      dt = new Date(tsOrIso > 1e12 ? tsOrIso : tsOrIso * 1000);
    } else {
      let normalized = String(tsOrIso).trim().replace(' ', 'T');
      if (!/[zZ]|[+-]\d{2}:?\d{2}$/.test(normalized)) {
        normalized += 'Z';
      }
      dt = new Date(normalized);
    }
    if (isNaN(dt.getTime())) return '';
    const fmt = new Intl.DateTimeFormat('zh-TW', {
      timeZone: 'Asia/Taipei',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    });
    return `${fmt.format(dt)}（台北）`;
  } catch (e) {
    return '';
  }
};

export const formatSilverShort = (num) => {
  const n = Number(num) || 0;
  const abs = Math.abs(n);
  const sign = n < 0 ? '-' : '';
  if (abs >= 1e8) return `${sign}${(abs / 1e6).toFixed(1)}M`;
  if (abs >= 1e6) return `${sign}${(abs / 1e6).toFixed(2)}M`;
  if (abs >= 1e4) return `${sign}${Math.round(abs / 1e3).toLocaleString()}K`;
  return formatNumber(n);
};

export const formatDailyVol = (vol) => {
  const v = Number(vol) || 0;
  if (v <= 0) return '無銷量';
  if (v < 1) return `${v.toFixed(1)} 件/日`;
  return `${Math.round(v)} 件/日`;
};

export const computeSafeBatchBreakdown = ({
  dailyVol = 0,
  unitCost = 0,
  unitProfit = 0,
  craftableQty = null,
  bubbleRisk = 'stable',
  safeBatchPct = 0.15,
  safeBatchCap = 50,
} = {}) => {
  const v = Number(dailyVol) || 0;
  const pct = Number(safeBatchPct) || 0.15;
  const cap = Number(safeBatchCap) || 0;
  const cQty = (craftableQty !== undefined && craftableQty !== null) ? Number(craftableQty) : null;

  if (cQty !== null && cQty <= 0) {
    return {
      qty: 0,
      baseQty: 0,
      capitalCap: 0,
      craftableCap: 0,
      limitReason: '現貨缺料 (0 件)',
      formulaText: '現貨可造量 = 0 → 安全批量 0 件',
    };
  }
  if (v <= 0) {
    return {
      qty: 0,
      baseQty: 0,
      capitalCap: 0,
      craftableCap: cQty,
      limitReason: '無近期黑市銷量 (0 件/日)',
      formulaText: '7 日日均銷量 = 0 → 安全批量 0 件',
    };
  }
  if (v < 1) {
    return {
      qty: 1,
      baseQty: 1,
      capitalCap: unitCost > 0 ? Math.max(1, Math.floor(1500000 / unitCost)) : null,
      craftableCap: cQty,
      limitReason: '低日銷試單 (1 件)',
      formulaText: `日均銷 ${v.toFixed(1)} < 1 → 保守試單 1 件`,
    };
  }

  const rawBase = v <= 100
    ? (v * pct)
    : (100.0 * pct + Math.sqrt((v - 100.0) * 100.0) * pct * 0.5);
  const baseQty = Math.max(1, Math.round(rawBase));
  const antiStuckCap = Math.max(1, Math.floor(v * 0.25));
  let qty = baseQty;
  const steps = [
    v <= 100
      ? `基礎量: round(${Math.round(v)} × ${Math.round(pct * 100)}%) = ${baseQty}`
      : `基礎量: round(100×${Math.round(pct * 100)}% + √((${Math.round(v)}-100)×100)×${(pct * 50).toFixed(1)}%) = ${baseQty}`,
  ];
  let limitReason = '銷量基礎比例';

  const TARGET_BATCH_PROFIT = 50000;
  if (unitProfit > 0 && qty * unitProfit < TARGET_BATCH_PROFIT) {
    const profitNeed = Math.ceil(TARGET_BATCH_PROFIT / unitProfit);
    const bumped = Math.min(Math.max(qty, profitNeed), antiStuckCap);
    if (bumped !== qty) {
      qty = bumped;
      steps.push(`低利補量(目標5萬/批, 上限25%日銷=${antiStuckCap}): → ${qty}`);
      limitReason = `單批補量至 5 萬門檻 (受25%日銷=${antiStuckCap}限制)`;
    }
  }

  let capitalCap = null;
  if (unitCost > 0) {
    capitalCap = Math.max(1, Math.floor(1500000 / unitCost));
    if (capitalCap < qty) {
      qty = capitalCap;
      steps.push(`150萬單批資金上限: ⌊1,500,000 ÷ ${formatNumber(unitCost)}⌋ = ${capitalCap}`);
      limitReason = `單批 150 萬資金上限 (⌊1,500,000÷${formatNumber(unitCost)}⌋=${capitalCap})`;
    }
  }

  if (cQty !== null && cQty > 0 && cQty < qty) {
    qty = Math.floor(cQty);
    steps.push(`盤口現貨深度上限: ${qty}`);
    limitReason = `現貨可造上限 (${qty} 件)`;
  }

  if (bubbleRisk === 'high_risk') {
    qty = Math.max(1, Math.floor(qty / 2));
    steps.push(`暴漲泡沫風險折半: ÷2 → ${qty}`);
    limitReason = `⚠️ 暴漲泡沫折半 (${qty} 件)`;
  }

  if (cap > 0 && cap < qty) {
    qty = cap;
    steps.push(`單品封頂設定: min(..., ${cap}) = ${cap}`);
    limitReason = `單品封頂 ${cap} 件`;
  }

  qty = Math.max(1, Math.round(qty));
  return {
    qty,
    baseQty,
    capitalCap,
    craftableCap: cQty,
    limitReason,
    formulaText: steps.join(' → ') + ` ⇒ 安全批量 ${qty} 件`,
  };
};

export const getMaterialSpreadStatus = (m) => {
  if (!m) {
    return { code: 'no_caerleon', label: '紅城無資料', detail: '缺紅城報價', badgeClass: 'bg-slate-800 text-slate-400 border border-slate-600/60' };
  }
  const hasCaerleon = (m.caerleon_price || 0) > 0 && (m.sell_min || m.caerleon_price || 0) > 0;
  if (!hasCaerleon) {
    return { code: 'no_caerleon', label: '紅城無資料', detail: '缺紅城賣單報價', badgeClass: 'bg-slate-800 text-slate-400 border border-slate-600/60' };
  }
  const diff = Number(m.price_diff || 0);
  const pct = Number(m.price_diff_pct || 0);
  if (diff < 0) {
    return {
      code: 'origin_expensive',
      label: '產地較貴，不建議搬',
      detail: `產地貴 ${formatNumber(Math.abs(diff))} 銀`,
      badgeClass: 'bg-rose-950/80 text-rose-300 border border-rose-700/60',
    };
  }
  if (pct < 5) {
    return {
      code: 'small_spread',
      label: '價差小 (<5%)',
      detail: diff > 0 ? `產地僅省 ${formatNumber(diff)} 銀 (${pct}%)` : '兩地持平',
      badgeClass: 'bg-amber-950/60 text-amber-300 border border-amber-700/50',
    };
  }
  return {
    code: 'haul',
    label: '建議搬運',
    detail: `產地省 ${formatNumber(diff)} 銀 (-${pct}%)`,
    badgeClass: 'bg-emerald-950/80 text-emerald-300 border border-emerald-700/60',
  };
};

export const GLOSSARY_ITEMS = [
  {
    key: 'craftable_depth',
    title: '現貨可造 / 缺料 / 深度不足',
    category: '供給深度',
    summary: '依據最新材料賣單庫存，反推不缺貨條件下最多能一次買齊的材料件數。',
    detail: '若配方任一材料在該城市無賣單報價或現貨不足 1 件所需數量，會判定為「缺料 (0 件)」，安全批量自動歸 0 並沉底排序，避免買到一半缺貨卡單。',
  },
  {
    key: 'safe_batch',
    title: '安全批量 (Safe Batch) 計算公式',
    category: '風控量化',
    summary: '結合日均銷量、5 萬低利補量、單批 150 萬資金上限、現貨深度、暴漲折半與單品封頂的精算建議量。',
    detail: '步驟：(1) 缺料(0)或無銷量(0/日)直接為 0；(2) 日銷≤100 取 round(日銷×15%)，日銷>100 取 round(15 + √((日銷-100)×100)×7.5%)；(3) 若單批淨利<5萬則補量至 ≤25%日銷；(4) 受限於 ⌊1,500,000 ÷ 實質單件成本⌋ 資金上限；(5) 受限於現貨可造量；(6) ⚠️暴漲折半後再套用單品封頂(預設50)。把滑鼠移到【🛡️ +批量】按鈕上，或直接點擊裝備展開明細，皆可直接查看該品項的完整算式與命中限制（手機點按卡片即可展開）。',
  },
  {
    key: 'realizable_vs_daily',
    title: '安全批量可實現利潤 vs 理論每日極限',
    category: '利潤指標',
    summary: '「安全批量利潤」是按建議批量實際能落袋的穩健利潤；「理論每日極限」假設吃滿整日黑市 100% 交易量。',
    detail: '實戰中還有其他玩家競爭出貨，建議以「安全批量可實現利潤（單批 / 2批日穩健）」作為首要選品與排序依據，「理論每日極限」僅供上限參考。',
  },
  {
    key: 'effective_tax',
    title: '實效手續費 (市場稅 + 掛單費)',
    category: '交易成本',
    summary: '直接砸單出貨僅扣市場交易稅 (預設 Premium 4.0%)；掛單出貨需另加設定費 2.5% (合計 6.5%)。',
    detail: '黑市收購單高於掛單底價時可部分砸單吃現價；掛單模式則透過向下相容與 7 天成交均價確保穩健掛出。',
  },
  {
    key: 'rrr',
    title: '資源返還率 (RRR)',
    category: '製造成本',
    summary: '工坊製造時直接返還的材料比例，真實淨耗材 = 1 - RRR。',
    detail: '紅城無專注預設 15.2%、下專注 47.9%；五大皇家加成城 & 迷霧城 Brecilien（背包/披風）無專注 24.8%、下專注 47.9%。皇家分頁亦包含紅城作為基準對照。',
  },
  {
    key: 'silver_per_focus',
    title: '專注效率 (銀 / 專注點)',
    category: '專注決策',
    summary: '計算公式：(下專注單件淨利 - 無專注單件淨利) ÷ 單件實耗專注點數 (FCE)。',
    detail: '每日專注僅恢復 10,000 點，務必優先將專注燃燒在「銀/點」最高的裝備上；若銀/點過低，無專注直接量大製造反而更划算。',
  },
  {
    key: 'journal_subsidy',
    title: '日誌折現 (工人產出 / 直售)',
    category: '副產品補貼',
    summary: '製造獲得的武器/防具名譽自動填滿空工匠日誌，依「滿日誌 - 空日誌」市場淨差額換算每件裝備折抵額。',
    detail: '若採「.0 用符石附魔轉 .1」，由於只有製造 .0 階段產生製造名譽，日誌收益依 Flat (.0) 基礎名譽計算，不重複灌水。',
  },
  {
    key: 'qb_quality',
    title: 'QB 品質加權與 Q1~Q5 向下相容',
    category: '品質定價',
    summary: '依據內外圈專精與海怪沙拉 (+200 QB) 算出實際做出 Q1~Q5 的機率分布。',
    detail: '黑市買單可「以高品質滿足低品質需求」（例如 Q3 傑出價若低於 Q2 優良，實際可視為至少賣到 Q2 買單價），稱為向下相容保底 (eff_price)。',
  },
  {
    key: 'iv_station_fee',
    title: '物品價值 (IV) 與工坊店稅',
    category: '製造雜支',
    summary: '每 100 點營養值銀幣費 = 玩家設定店稅；單件工坊手續費 = 總原料 IV × 0.1125 × (店稅 ÷ 100)。',
    detail: '高階 (.2 / .3) 裝備 IV 指數倍增，紅城地皮店稅對邊際毛利影響極大，可在控制列隨時調整目前工坊費率。',
  },
  {
    key: 'digestion_days',
    title: '消化天數 (保守出貨週期)',
    category: '流動性風控',
    summary: '依據批量清單件數 ÷ (黑市日均銷量 × 40% 保守市佔率) 估算安全賣完所需天數。',
    detail: '1~2 天內可消化屬高周轉黃金品項；超過 5 天代表單批產能相對市場需求過大，建議拆分多款裝備分散風險。',
  },
  {
    key: 'order_vs_instant',
    title: '掛單出貨 vs 即時砸單',
    category: '出貨策略',
    summary: '「即時砸單」立即吃黑市最高買單換現金 (扣 4% 稅)；「掛單出貨」依合理穩健價上架等待黑市演算法掃貨 (扣 6.5% 稅費)。',
    detail: '若即時買單出現「⚠️ 暴漲」泡沫，代表頂部買單極薄，推薦只用 1~2 件砸單吃現價，其餘掛單以防價格雪崩虧損。',
  },
];

export const getPriceAgeBadgeClass = (level) => {
  if (level === 'fresh') return 'bg-emerald-950 text-emerald-300 border border-emerald-800';
  if (level === 'recent') return 'bg-sky-950 text-sky-300 border border-sky-800';
  if (level === 'stale') return 'bg-rose-950 text-rose-300 border border-rose-800 animate-pulse';
  return 'bg-gray-800 text-gray-400 border border-gray-700';
};

export const getBubbleBadgeClass = (risk) => {
  if (risk === 'high_risk') return 'bg-rose-950 text-rose-300 border border-rose-800 shadow-sm animate-pulse';
  if (risk === 'trough') return 'bg-indigo-950 text-indigo-300 border border-indigo-800';
  if (risk === 'stable') return 'bg-emerald-950/60 text-emerald-400 border border-emerald-800/60';
  return 'bg-gray-800 text-gray-400 border border-gray-700';
};

export const getLiquidityBadgeClass = (rating) => {
  if (rating === '高流通') return 'bg-emerald-950 text-emerald-300 border border-emerald-800';
  if (rating === '中流通') return 'bg-amber-950 text-amber-300 border border-amber-800';
  return 'bg-gray-800 text-gray-400 border border-gray-700';
};

export const getCityBadgeClass = (cityId) => {
  if (cityId === 'Fort Sterling') return 'bg-sky-950 text-sky-300 border-sky-700/60';
  if (cityId === 'Lymhurst') return 'bg-emerald-950 text-emerald-300 border-emerald-700/60';
  if (cityId === 'Bridgewatch') return 'bg-amber-950 text-amber-300 border-amber-700/60';
  if (cityId === 'Martlock') return 'bg-blue-950 text-blue-300 border-blue-700/60';
  if (cityId === 'Thetford') return 'bg-purple-950 text-purple-300 border-purple-700/60';
  if (cityId === 'Brecilien') return 'bg-teal-950 text-teal-300 border-teal-700/60';
  return 'bg-red-950 text-red-300 border-red-700/60';
};

export const getTierBadgeClass = (tier) => {
  if (!tier) return 'bg-gray-800 text-gray-300';
  const cleanTier = tier.toString().startsWith('T') ? tier.toString().slice(1) : tier.toString();
  if (cleanTier.startsWith('4')) return 'bg-sky-950 text-sky-400 border border-sky-800';
  if (cleanTier.startsWith('5')) return 'bg-red-950 text-red-400 border border-red-800';
  if (cleanTier.startsWith('6')) return 'bg-amber-950 text-amber-400 border border-amber-800';
  if (cleanTier.startsWith('7')) return 'bg-purple-950 text-purple-300 border border-purple-800';
  if (cleanTier.startsWith('8')) return 'bg-amber-400/20 text-yellow-300 border border-yellow-600';
  return 'bg-gray-800 text-gray-300';
};

export const getMaterialApiId = (matType, tier) => {
  const parts = String(tier).split('.');
  const baseTier = parts[0];
  const enchant = parts[1] || '0';
  const suffix = (enchant !== '0' && enchant !== '') ? `_LEVEL${enchant}@${enchant}` : '';
  return `T${baseTier}_${matType}${suffix}`;
};

export const matchItemCategory = (item, target) => {
  if (!target || target === 'none') return false;
  if (target === 'all') return true;

  if (target === '金屬頭盔' || target === '板甲頭盔') return (item.subcat === '板甲頭盔' || item.subcat === '板甲防具') && item.name.includes('頭盔');
  if (target === '金屬護甲' || target === '板甲護甲') return (item.subcat === '板甲護甲' || item.subcat === '板甲防具') && item.name.includes('護甲');
  if (target === '金屬長靴' || target === '板甲長靴') return (item.subcat === '板甲長靴' || item.subcat === '板甲防具') && item.name.includes('長靴');

  if (target === '皮甲兜帽') return (item.subcat === '皮甲兜帽' || item.subcat === '皮甲防具') && item.name.includes('兜帽');
  if (target === '皮外套') return (item.subcat === '皮外套' || item.subcat === '皮甲防具') && item.name.includes('外套');
  if (target === '皮鞋') return (item.subcat === '皮鞋' || item.subcat === '皮甲防具') && item.name.includes('鞋');

  if (target === '布甲風帽') return (item.subcat === '布甲風帽' || item.subcat === '布甲防具') && item.name.includes('風帽');
  if (target === '布長袍') return (item.subcat === '布長袍' || item.subcat === '布甲防具') && item.name.includes('長袍');
  if (target === '布便鞋') return (item.subcat === '布便鞋' || item.subcat === '布甲防具') && item.name.includes('便鞋');

  if (target === '盾牌') return item.name.includes('盾牌');
  if (target === '火炬') return item.name.includes('火炬');
  if (target === '咒法之書') return item.name.includes('咒法之書') || item.name.includes('寶典');
  if (target === '背包') return item.name.includes('背包') || item.subcat === '背包';
  if (target === '披風') return item.name.includes('披風') || item.subcat === '披風';

  if (item.subcat === target) return true;
  if (item.name.includes(target)) return true;

  return false;
};

export const MARKET_CITIES = [
  { id: 'Fort Sterling', short: '白城', zh: '白城 (Fort Sterling)', badgeClass: 'bg-sky-950 text-sky-300 border-sky-700/60' },
  { id: 'Martlock', short: '藍城', zh: '藍城 (Martlock)', badgeClass: 'bg-blue-950 text-blue-300 border-blue-700/60' },
  { id: 'Lymhurst', short: '綠城', zh: '綠城 (Lymhurst)', badgeClass: 'bg-emerald-950 text-emerald-300 border-emerald-700/60' },
  { id: 'Thetford', short: '紫城', zh: '紫城 (Thetford)', badgeClass: 'bg-purple-950 text-purple-300 border-purple-700/60' },
  { id: 'Bridgewatch', short: '黃城', zh: '黃城 (Bridgewatch)', badgeClass: 'bg-amber-950 text-amber-300 border-amber-700/60' },
  { id: 'Caerleon', short: '紅城', zh: '紅城 (Caerleon)', badgeClass: 'bg-red-950 text-red-300 border-red-700/60' },
  { id: 'Brecilien', short: '迷霧城', zh: '迷霧城 (Brecilien)', badgeClass: 'bg-teal-950 text-teal-300 border-teal-700/60' },
];

export const getArtifactTierBadgeClass = (artTier) => {
  if (artTier === 'rune') return 'bg-sky-950/90 text-sky-300 border border-sky-700/70';
  if (artTier === 'soul') return 'bg-rose-950/90 text-rose-300 border border-rose-700/70';
  if (artTier === 'relic') return 'bg-purple-950/90 text-purple-300 border border-purple-700/70';
  if (artTier === 'avalon') return 'bg-amber-950/90 text-amber-300 border border-amber-500/70';
  return 'bg-gray-800 text-gray-300 border border-gray-700';
};

export const getArtifactTierShortLabel = (artTier) => {
  if (artTier === 'rune') return '符文';
  if (artTier === 'soul') return '魂石';
  if (artTier === 'relic') return '遺跡';
  if (artTier === 'avalon') return '阿瓦隆';
  return '神器';
};

export const getRoyalItemCost = (item, isFocus, forceRune = null) => {
  if (!item) return 0;
  const isArt = !!item.is_artifact;
  const artCost = isArt ? (item.artifact_royal_price || 0) : 0;
  if (isArt && artCost <= 0) return 0;
  const useRune = (forceRune !== null && forceRune !== undefined)
    ? !!(forceRune && item.rune_enchant && item.rune_enchant.applicable)
    : !!(item.rune_enchant && item.rune_enchant.royal_is_cheaper);
  if (useRune) {
    const c = isFocus ? item.rune_enchant.royal_enchant_cost_focus : item.rune_enchant.royal_enchant_cost_no_focus;
    if (c > 0) return c;
  }
  const raw = item.royal_raw_cost || item.raw_cost || 0;
  if (raw <= 0) return 0;
  const rrr = isFocus
    ? (item.royal_rrr_focus || 0.479)
    : (item.royal_rrr_no_focus || 0.248);
  return Math.round(raw * (1.0 - rrr)) + artCost;
};

// 模擬在工坊返還機制下，持有 initialMats 份材料循環製作，最多可製作幾件裝備
export const simulateCraftCount = (initialMats, perPiece, rrr) => {
  if (perPiece <= 0) return 0;
  let mats = Math.floor(initialMats);
  let crafted = 0;
  let guard = 0;
  while (mats >= perPiece && guard < 100000) {
    const batch = Math.floor(mats / perPiece);
    const used = batch * perPiece;
    crafted += batch;
    mats = mats - used + Math.floor(used * rrr);
    guard++;
  }
  return crafted;
};

// 二分搜尋：找出返還後繼續製作能做滿 targetQty 件的「最小精準採購量」
export const calcExactRecycledBuyQty = (perPiece, targetQty, rrr) => {
  if (perPiece <= 0 || targetQty <= 0) return 0;
  const gross = perPiece * targetQty;
  if (rrr <= 0) return gross;
  let lo = Math.max(perPiece, Math.floor(gross * (1.0 - rrr)));
  let hi = gross;
  let ans = gross;
  while (lo <= hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (simulateCraftCount(mid, perPiece, rrr) >= targetQty) {
      ans = mid;
      hi = mid - 1;
    } else {
      lo = mid + 1;
    }
  }
  return ans;
};

// 單品項採精準模擬，多品項共用材料池採淨耗加最小尾數緩衝
export const computeExactPoolBuyQty = (entry) => {
  if (entry.is_rune) return entry.gross_qty;
  if (entry.item_count === 1) {
    return calcExactRecycledBuyQty(entry.single_per_piece, entry.single_qty, entry.single_rrr);
  }
  const gross = entry.gross_qty || 0;
  if (gross <= 0) return 0;
  const rawNet = entry.raw_net_float || 0;
  const weightedRrr = 1.0 - (rawNet / gross);
  const tailBuffer = Math.ceil((entry.min_per_piece || 1) * Math.max(0, weightedRrr));
  return Math.min(gross, Math.max(entry.max_per_piece || 1, Math.ceil(rawNet + tailBuffer)));
};
