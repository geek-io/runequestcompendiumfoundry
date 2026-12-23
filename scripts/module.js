/**
 * RuneQuest: Glorantha Compendium — module entry point.
 *
 * Registers the Compendium Browser, adds an "RQG Compendium Browser" button to the
 * Compendium sidebar, and exposes `game.modules.get(MODULE_ID).api.open()`.
 */
import { CompendiumBrowser } from "./compendium-browser.js";
import { MODULE_ID } from "./constants.js";

Hooks.once("init", () => {
  game.settings.register(MODULE_ID, "includeOtherPacks", {
    name: "RQGCB.Settings.IncludeOtherPacks.Name",
    hint: "RQGCB.Settings.IncludeOtherPacks.Hint",
    scope: "client",
    config: true,
    type: Boolean,
    default: false,
  });

  game.keybindings.register(MODULE_ID, "openBrowser", {
    name: "RQGCB.Keybinding.Open",
    editable: [],
    onDown: () => {
      CompendiumBrowser.open();
      return true;
    },
  });

  const mod = game.modules.get(MODULE_ID);
  if (mod) mod.api = { open: (options) => CompendiumBrowser.open(options), CompendiumBrowser };
});

/** Add the browser button to the Compendium sidebar header. */
Hooks.on("renderCompendiumDirectory", (app, html) => {
  const root = html instanceof HTMLElement ? html : html?.[0];
  if (!root || root.querySelector(".rqgcb-open-browser")) return;
  const button = document.createElement("button");
  button.type = "button";
  button.classList.add("rqgcb-open-browser");
  button.innerHTML = `<i class="fa-solid fa-book-atlas"></i> ${game.i18n.localize("RQGCB.Browser.Open")}`;
  button.addEventListener("click", (ev) => {
    ev.preventDefault();
    CompendiumBrowser.open();
  });
  const target =
    root.querySelector(".header-actions") ??
    root.querySelector(".directory-header .action-buttons") ??
    root.querySelector(".directory-header") ??
    root;
  target.append(button);
});
