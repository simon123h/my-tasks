<script setup lang="ts">
import { ArrowLeft } from "@lucide/vue";
import { activeLang, setLang, t } from "../stores/i18n";
import { activeTheme, THEMES } from "../stores/theme";

const emit = defineEmits<{ (e: "close"): void }>();
const appVersion = __APP_VERSION__;
</script>

<template>
  <div class="settings-page">
    <header class="page-header">
      <button type="button" class="back-btn" @click="emit('close')">
        <ArrowLeft :size="16" />
      </button>
      <h3>{{ t.settings }}</h3>
    </header>

    <div class="section">
      <div class="section-title">{{ t.language }}</div>
      <div class="lang-row">
        <button class="theme-btn" :class="{ active: activeLang === 'en' }" @click="setLang('en')">English</button>
        <button class="theme-btn" :class="{ active: activeLang === 'de' }" @click="setLang('de')">Deutsch</button>
      </div>
    </div>

    <div class="section">
      <div class="section-title">{{ t.colorTheme }}</div>
      <div class="theme-grid">
        <button v-for="th in THEMES" :key="th.id" class="theme-btn" :class="{ active: activeTheme === th.id }" @click="activeTheme = th.id">
          <span class="theme-dot" :style="{ background: th.color }" />
          {{ th.label }}
        </button>
      </div>
    </div>

    <div class="section version-section">
      <div class="section-title">{{ t.version }}</div>
      <div class="version-value">{{ appVersion }}</div>
    </div>
  </div>
</template>

<style scoped>
.settings-page {
  padding: 1.5rem 2rem;
  max-width: 640px;
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
  overflow-y: auto;
}
.page-header {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}
.page-header h3 {
  margin: 0;
  font-size: 1.2rem;
}
.back-btn {
  background: transparent;
  border: 1px solid var(--theme-border);
  border-radius: 6px;
  padding: 0.3rem 0.45rem;
  cursor: pointer;
  color: var(--theme-text-muted);
  display: inline-flex;
}
.back-btn:hover {
  background: var(--theme-bg-column);
  color: var(--theme-text-main);
}
.section-title {
  font-size: 0.85rem;
  font-weight: 600;
  margin-bottom: 0.6rem;
  color: var(--theme-text-muted);
}
.lang-row {
  display: grid;
  grid-template-columns: repeat(2, 160px);
  gap: 0.5rem;
}
.theme-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.5rem;
}
.theme-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  padding: 0.55rem 0.6rem;
  border-radius: 8px;
  border: 1px solid var(--theme-border);
  background: var(--theme-bg-column);
  color: var(--theme-text-main);
  font-size: 0.84rem;
  cursor: pointer;
}
.theme-dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  flex-shrink: 0;
}
.theme-btn.active {
  border-color: var(--theme-primary);
  box-shadow: 0 0 0 2px var(--theme-primary);
  font-weight: 600;
}
.version-section {
  border-top: 1px solid var(--theme-border);
  padding-top: 1rem;
}
.version-value {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.85rem;
  color: var(--theme-text-muted);
}
</style>
