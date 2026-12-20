import { createApp } from "vue";
import App from "./App.vue";
import { connect } from "./board.js";
import "./style.css";

createApp(App).mount("#app");
connect();
