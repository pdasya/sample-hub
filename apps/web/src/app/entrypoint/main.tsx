import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { LANGUAGE } from "@/shared/config";

import { App } from "../app";

import "../styles/index.css";

const root = document.getElementById("root");

if (root === null) {
  throw new Error("The page has no root element");
}

document.documentElement.lang = LANGUAGE;

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
