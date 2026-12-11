// 前端主入口：組裝各業務領域 Composable 並掛載 Vue 3 應用
import {
  workshopOptions,
  tierOptions,
  allTiers,
  royalCityOptions,
  formatMaterialAge,
  formatNumber,
  formatTime,
  getPriceAgeBadgeClass,
  getBubbleBadgeClass,
  getLiquidityBadgeClass,
  getCityBadgeClass,
  getTierBadgeClass,
} from './utils.js';
import { createCoreState } from './state.js';
import { useLedger } from './ledger.js';
import { useSpecs } from './specs.js';
import { useRadar } from './radar.js';
import { useRoyal } from './royal.js';
import { useBatch } from './batch.js';
import { useMammoth } from './mammoth.js';

const { createApp, onMounted } = window.Vue;

createApp({
  setup() {
    const state = createCoreState();
    const specHooks = { recomputeEquipment: null };
    const ledger = useLedger(state);
    const specs = useSpecs(state, ledger, specHooks);
    const radar = useRadar(state, specs);
    specHooks.recomputeEquipment = (eq) => {
      radar.recomputeItemRuneEnchant(eq);
      radar.recomputeItemRoyalDepth(eq);
    };
    const royal = useRoyal(state, radar);
    const batch = useBatch(state, specs, radar, ledger);
    const mammoth = useMammoth(state);

    onMounted(async () => {
      await specs.loadSpecsData();
      await radar.loadRadarData();
      await ledger.loadLedgerData();
      state.settingsForm.value.server = state.serverKey.value;
      if (state.batchList.value.length > 0 && state.batchSourceMode.value === 'buy') {
        batch.fetchBatchMarketDepth();
      }
    });

    return {
      // 靜態選項與純格式化函式
      workshopOptions,
      tierOptions,
      allTiers,
      royalCityOptions,
      formatMaterialAge,
      formatNumber,
      formatTime,
      getPriceAgeBadgeClass,
      getBubbleBadgeClass,
      getLiquidityBadgeClass,
      getCityBadgeClass,
      getTierBadgeClass,
      // 共享狀態 refs 與通用互動
      ...state,
      // 業務領域 Composable 匯出
      ...ledger,
      ...specs,
      ...radar,
      ...royal,
      ...batch,
      ...mammoth,
    };
  },
}).mount('#app');
