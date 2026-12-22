import { createApp } from "vue";
import { createPinia } from "pinia";
import "./styles/themes.css";
import "./stores/theme";
import App from "./App.vue";

createApp(App).use(createPinia()).mount("#app");
