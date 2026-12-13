// 前端主入口：組裝各業務領域 Composable 並掛載 Vue 3 應用
import {
  workshopOptions,
  tierOptions,
  allTiers,
  royalCityOptions,
  GLOSSARY_ITEMS,
  formatMaterialAge,
  formatNumber,
  formatSilverShort,
  formatTime,
  formatTaipeiDateTime,
  getMaterialSpreadStatus,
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

const { createApp, onMounted, onUnmounted } = window.Vue;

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

    const handleGlobalKeydown = (e) => {
      if (e.key === 'Escape') {
        if (state.showGlossaryModal.value) state.showGlossaryModal.value = false;
        else if (state.showBackupModal.value) state.showBackupModal.value = false;
        else if (state.showSettingsModal.value) state.showSettingsModal.value = false;
        else if (state.showDepthModal.value) state.showDepthModal.value = false;
      }
    };

    onMounted(async () => {
      window.addEventListener('keydown', handleGlobalKeydown);
      await specs.loadSpecsData();
      await radar.loadRadarData();
      await ledger.loadLedgerData();
      state.settingsForm.value.server = state.serverKey.value;
      if (state.batchList.value.length > 0 && state.batchSourceMode.value === 'buy') {
        batch.fetchBatchMarketDepth();
      }
    });

    onUnmounted(() => {
      window.removeEventListener('keydown', handleGlobalKeydown);
    });

    return {
      // 靜態選項與純格式化函式
      workshopOptions,
      tierOptions,
      allTiers,
      royalCityOptions,
      GLOSSARY_ITEMS,
      formatMaterialAge,
      formatNumber,
      formatSilverShort,
      formatTime,
      formatTaipeiDateTime,
      getMaterialSpreadStatus,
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
