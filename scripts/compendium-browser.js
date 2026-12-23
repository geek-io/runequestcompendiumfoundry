import { MODULE_ID } from "./constants.js";

const { ApplicationV2, HandlebarsApplicationMixin } = foundry.applications.api;

/** Item types of the rqg system, in the order the browser lists them. */
const TYPE_ORDER = [
  "spiritMagic",
  "runeMagic",
  "sorcery",
  "rune",
  "cult",
  "skill",
  "passion",
  "weapon",
  "armor",
  "gear",
  "character",
  "journal",
];

const TYPE_ICONS = {
  spiritMagic: "fa-solid fa-hand-sparkles",
  runeMagic: "fa-solid fa-sun",
  sorcery: "fa-solid fa-scroll",
  rune: "fa-solid fa-circle-nodes",
  cult: "fa-solid fa-place-of-worship",
  skill: "fa-solid fa-person-running",
  passion: "fa-solid fa-heart",
  weapon: "fa-solid fa-khanda",
  armor: "fa-solid fa-shield-halved",
  gear: "fa-solid fa-sack-xmark",
  character: "fa-solid fa-user",
  journal: "fa-solid fa-book-open",
};

const INDEX_FIELDS = [
  "img",
  "type",
  "folder",
  "system.points",
  "system.isVariable",
  "system.isStackable",
  "system.isOneUse",
  "system.category",
  "system.baseChance",
  "system.price.real",
  "system.encumbrance",
  "system.absorbs",
  "system.runeType",
  "system.deity",
  "system.defaultUsage",
  "system.isNatural",
  "system.isProjectile",
  `flags.${MODULE_ID}.book`,
  `flags.${MODULE_ID}.bookKey`,
  `flags.${MODULE_ID}.page`,
  `flags.${MODULE_ID}.runes`,
  `flags.${MODULE_ID}.damage`,
  `flags.${MODULE_ID}.kind`,
];

const PAGE_SIZE = 200;

/**
 * A searchable browser over the module's compendium packs (and optionally every other
 * Item, Actor and Journal compendium). Rows can be dragged onto actor sheets, the canvas,
 * or the sidebar; clicking a row shows its description, double-clicking opens its sheet.
 */
export class CompendiumBrowser extends HandlebarsApplicationMixin(ApplicationV2) {
  static #instance = null;

  /** Open (or bring to front) the single browser window. */
  static open(options = {}) {
    if (!this.#instance) this.#instance = new this(options);
    if (options.type) this.#instance.filters.type = options.type;
    this.#instance.render({ force: true });
    return this.#instance;
  }

  static DEFAULT_OPTIONS = {
    id: "rqg-compendium-browser",
    classes: ["rqgcb"],
    tag: "div",
    window: {
      title: "RQGCB.Browser.Title",
      icon: "fa-solid fa-book-atlas",
      resizable: true,
    },
    position: { width: 1080, height: 760 },
    actions: {
      selectType: CompendiumBrowser.#onSelectType,
      openSheet: CompendiumBrowser.#onOpenSheet,
      importEntry: CompendiumBrowser.#onImportEntry,
      resetFilters: CompendiumBrowser.#onResetFilters,
      refreshIndex: CompendiumBrowser.#onRefreshIndex,
      showMore: CompendiumBrowser.#onShowMore,
      sortBy: CompendiumBrowser.#onSortBy,
    },
  };

  static PARTS = {
    sidebar: { template: `modules/${MODULE_ID}/templates/browser-sidebar.hbs` },
    results: { template: `modules/${MODULE_ID}/templates/browser-results.hbs`, scrollable: [".rqgcb-list"] },
    preview: { template: `modules/${MODULE_ID}/templates/browser-preview.hbs`, scrollable: [".rqgcb-preview-body"] },
  };

  constructor(options = {}) {
    super(options);
    this.filters = CompendiumBrowser.defaultFilters();
    this.entries = null;
    this.selected = null;
    this.limit = PAGE_SIZE;
    this.sort = { key: "name", dir: 1 };
    this._searchTimer = null;
  }

  static defaultFilters() {
    return { type: "all", text: "", folder: "", book: "", rune: "", points: "", category: "" };
  }

  /* ---------------------------------------- */
  /*  Index                                   */
  /* ---------------------------------------- */

  /** Packs the browser reads. */
  get packs() {
    const includeOthers = game.settings.get(MODULE_ID, "includeOtherPacks");
    return game.packs.filter((p) => {
      if (!["Item", "Actor", "JournalEntry"].includes(p.documentName)) return false;
      if (p.metadata.packageName === MODULE_ID) {
        // the rules-description journals are reached through the item descriptions
        return p.metadata.name !== "descriptions";
      }
      if (!includeOthers) return false;
      if (!p.visible) return false;
      if (p.documentName === "Item" || p.documentName === "Actor") {
        return !p.metadata.system || p.metadata.system === "rqg";
      }
      return p.documentName === "JournalEntry";
    });
  }

  async loadIndex(force = false) {
    if (this.entries && !force) return this.entries;
    const entries = [];
    for (const pack of this.packs) {
      let index;
      try {
        index = await pack.getIndex({ fields: INDEX_FIELDS });
      } catch (err) {
        console.warn(`${MODULE_ID} | Could not index ${pack.collection}`, err);
        continue;
      }
      const folders = new Map();
      for (const f of pack.folders ?? []) folders.set(f.id, f);
      const folderPath = (id) => {
        const names = [];
        let f = folders.get(id);
        while (f) {
          names.unshift(f.name);
          f = f.folder ? folders.get(f.folder.id ?? f.folder) : null;
        }
        return names.join(" / ");
      };
      for (const e of index) {
        const flags = foundry.utils.getProperty(e, `flags.${MODULE_ID}`) ?? {};
        let type = e.type;
        if (pack.documentName === "JournalEntry") type = flags.kind === "sorcery" ? "sorcery" : "journal";
        if (pack.documentName === "Actor") type = "character";
        const sys = e.system ?? {};
        entries.push({
          uuid: e.uuid ?? `Compendium.${pack.collection}.${pack.documentName}.${e._id}`,
          id: e._id,
          name: e.name,
          img: e.img || (pack.documentName === "JournalEntry" ? "icons/svg/book.svg" : "icons/svg/item-bag.svg"),
          type,
          documentName: pack.documentName,
          pack: pack.collection,
          packLabel: pack.metadata.label,
          folder: folderPath(e.folder),
          book: flags.bookKey ?? (pack.metadata.packageName === MODULE_ID ? "" : "other"),
          bookTitle: flags.book ?? pack.metadata.label,
          page: flags.page ?? null,
          runes: flags.runes ?? [],
          points: sys.points ?? null,
          variable: !!sys.isVariable,
          stackable: !!sys.isStackable,
          oneUse: !!sys.isOneUse,
          category: sys.category ?? sys.runeType ?? "",
          baseChance: sys.baseChance ?? null,
          price: sys.price?.real ?? null,
          enc: sys.encumbrance ?? null,
          absorbs: sys.absorbs ?? null,
          damage: flags.damage ?? "",
          searchText: `${e.name} ${folderPath(e.folder)} ${(flags.runes ?? []).join(" ")}`.toLowerCase(),
        });
      }
    }
    this.entries = entries;
    return entries;
  }

  /* ---------------------------------------- */
  /*  Filtering                               */
  /* ---------------------------------------- */

  filtered() {
    const f = this.filters;
    const words = f.text.toLowerCase().split(/\s+/).filter(Boolean);
    let list = (this.entries ?? []).filter((e) => {
      if (f.type !== "all" && e.type !== f.type) return false;
      if (f.book && e.book !== f.book) return false;
      if (f.folder && !e.folder.startsWith(f.folder)) return false;
      if (f.rune && !e.runes.includes(f.rune)) return false;
      if (f.category && e.category !== f.category) return false;
      if (f.points) {
        if (f.points === "variable") {
          if (!e.variable) return false;
        } else if (String(e.points) !== f.points) return false;
      }
      return words.every((w) => e.searchText.includes(w));
    });
    const { key, dir } = this.sort;
    list.sort((a, b) => {
      const av = a[key] ?? "";
      const bv = b[key] ?? "";
      if (typeof av === "number" && typeof bv === "number") return (av - bv) * dir;
      return String(av).localeCompare(String(bv), game.i18n.lang, { numeric: true }) * dir;
    });
    return list;
  }

  /** Options for the filter drop-downs, computed from the entries of the selected type. */
  filterOptions() {
    const ofType = (this.entries ?? []).filter((e) => this.filters.type === "all" || e.type === this.filters.type);
    const uniq = (arr) => [...new Set(arr.filter((v) => v !== "" && v != null))];
    const topFolders = uniq(ofType.map((e) => e.folder.split(" / ")[0])).sort();
    const subFolders = uniq(ofType.map((e) => e.folder)).filter((f) => f.includes(" / ")).sort();
    const folders = [...topFolders, ...subFolders].sort();
    const runes = uniq(ofType.flatMap((e) => e.runes)).sort();
    const points = uniq(ofType.map((e) => e.points)).sort((a, b) => a - b).map(String);
    if (ofType.some((e) => e.variable)) points.push("variable");
    const categories = uniq(ofType.map((e) => e.category)).sort();
    const books = uniq(ofType.map((e) => e.book)).map((b) => ({
      value: b,
      label: ofType.find((e) => e.book === b)?.bookTitle ?? b,
    }));
    return { folders, runes, points, categories, books };
  }

  /* ---------------------------------------- */
  /*  Rendering                               */
  /* ---------------------------------------- */

  async _prepareContext(options) {
    await this.loadIndex();
    return { filters: this.filters };
  }

  async _preparePartContext(partId, context, options) {
    context = await super._preparePartContext(partId, context, options);
    if (partId === "sidebar") {
      const counts = {};
      for (const e of this.entries) counts[e.type] = (counts[e.type] ?? 0) + 1;
      context.types = [
        { id: "all", label: game.i18n.localize("RQGCB.Types.all"), icon: "fa-solid fa-layer-group", count: this.entries.length },
        ...TYPE_ORDER.filter((t) => counts[t]).map((t) => ({
          id: t,
          label: game.i18n.localize(`RQGCB.Types.${t}`),
          icon: TYPE_ICONS[t] ?? "fa-solid fa-circle",
          count: counts[t],
        })),
      ].map((t) => ({ ...t, active: t.id === this.filters.type }));
      context.options = this.filterOptions();
      context.includeOthers = game.settings.get(MODULE_ID, "includeOtherPacks");
    } else if (partId === "results") {
      const list = this.filtered();
      context.total = list.length;
      context.rows = list.slice(0, this.limit).map((e) => ({
        ...e,
        typeLabel: game.i18n.localize(`RQGCB.Types.${e.type}`),
        typeIcon: TYPE_ICONS[e.type] ?? "fa-solid fa-circle",
        detail: this.#detail(e),
        selected: this.selected?.uuid === e.uuid,
        runeText: e.runes.join(", "),
      }));
      context.more = list.length > this.limit;
      context.sort = this.sort;
    } else if (partId === "preview") {
      context.selected = this.selected;
    }
    return context;
  }

  #detail(e) {
    switch (e.type) {
      case "spiritMagic":
        return e.variable ? `${game.i18n.localize("RQGCB.Detail.Variable")}` : `${e.points} ${game.i18n.localize("RQGCB.Detail.Pts")}`;
      case "runeMagic":
        return [
          `${e.points} ${game.i18n.localize("RQGCB.Detail.Pts")}`,
          e.stackable ? game.i18n.localize("RQGCB.Detail.Stackable") : null,
          e.oneUse ? game.i18n.localize("RQGCB.Detail.OneUse") : null,
        ]
          .filter(Boolean)
          .join(" · ");
      case "skill":
        return `${game.i18n.localize("RQGCB.Detail.Base")} ${e.baseChance ?? 0}%`;
      case "weapon":
        return [e.damage, e.price ? `${e.price} L` : null].filter(Boolean).join(" · ");
      case "armor":
        return [e.absorbs != null ? `AP ${e.absorbs}` : null, e.price ? `${e.price} L` : null].filter(Boolean).join(" · ");
      case "gear":
        return e.price ? `${e.price} L` : "";
      default:
        return e.folder;
    }
  }

  _onRender(context, options) {
    super._onRender(context, options);
    const html = this.element;

    // text search (debounced, results part only so the input keeps focus)
    const search = html.querySelector("input[name=text]");
    if (search && !search.dataset.bound) {
      search.dataset.bound = "1";
      search.addEventListener("input", (ev) => {
        this.filters.text = ev.target.value;
        clearTimeout(this._searchTimer);
        this._searchTimer = setTimeout(() => {
          this.limit = PAGE_SIZE;
          this.render({ parts: ["results"] });
        }, 200);
      });
    }

    // drop-down filters
    for (const select of html.querySelectorAll("select[data-filter]")) {
      if (select.dataset.bound) continue;
      select.dataset.bound = "1";
      select.addEventListener("change", (ev) => {
        this.filters[ev.target.dataset.filter] = ev.target.value;
        this.limit = PAGE_SIZE;
        this.render({ parts: ["results"] });
      });
    }

    const others = html.querySelector("input[name=includeOthers]");
    if (others && !others.dataset.bound) {
      others.dataset.bound = "1";
      others.addEventListener("change", async (ev) => {
        await game.settings.set(MODULE_ID, "includeOtherPacks", ev.target.checked);
        await this.loadIndex(true);
        this.render();
      });
    }

    // rows: select on click, drag to sheets / canvas / sidebar
    for (const row of html.querySelectorAll(".rqgcb-row")) {
      if (row.dataset.bound) continue;
      row.dataset.bound = "1";
      row.addEventListener("click", (ev) => {
        if (ev.target.closest("[data-action]")) return;
        this.#select(row.dataset.uuid);
      });
      row.addEventListener("dblclick", () => this.#openSheet(row.dataset.uuid));
      row.addEventListener("dragstart", (ev) => {
        const e = this.entries.find((x) => x.uuid === row.dataset.uuid);
        if (!e) return;
        const type = e.documentName === "JournalEntry" ? "JournalEntry" : e.documentName;
        ev.dataTransfer.setData("text/plain", JSON.stringify({ type, uuid: e.uuid }));
        ev.dataTransfer.effectAllowed = "copy";
      });
    }
  }

  async #select(uuid) {
    const e = this.entries.find((x) => x.uuid === uuid);
    if (!e) return;
    const doc = await fromUuid(uuid);
    let html = foundry.utils.getProperty(doc ?? {}, `flags.${MODULE_ID}.description`) ?? "";
    if (!html && doc?.documentName === "Item") html = doc.system?.description ?? "";
    if (!html && doc?.documentName === "JournalEntry") html = doc.pages?.contents?.[0]?.text?.content ?? "";
    if (!html && doc?.documentName === "Actor") html = doc.system?.background?.biography ?? "";
    const TextEditor = foundry.applications.ux.TextEditor.implementation;
    const enriched = await TextEditor.enrichHTML(html, { relativeTo: doc, secrets: game.user.isGM });
    const facts = [];
    if (e.runes.length) facts.push({ label: game.i18n.localize("RQGCB.Facts.Runes"), value: e.runes.join(", ") });
    const d = this.#detail(e);
    if (d && d !== e.folder) facts.push({ label: game.i18n.localize("RQGCB.Facts.Summary"), value: d });
    if (e.folder) facts.push({ label: game.i18n.localize("RQGCB.Facts.Folder"), value: e.folder });
    facts.push({
      label: game.i18n.localize("RQGCB.Facts.Source"),
      value: e.page ? `${e.bookTitle}, p. ${e.page}` : e.packLabel,
    });
    this.selected = { ...e, enriched, facts, typeLabel: game.i18n.localize(`RQGCB.Types.${e.type}`) };
    this.render({ parts: ["results", "preview"] });
  }

  async #openSheet(uuid) {
    const doc = await fromUuid(uuid);
    doc?.sheet?.render(true);
  }

  /* ---------------------------------------- */
  /*  Actions                                 */
  /* ---------------------------------------- */

  static #onSelectType(event, target) {
    this.filters = { ...CompendiumBrowser.defaultFilters(), text: this.filters.text, type: target.dataset.type };
    this.limit = PAGE_SIZE;
    this.render({ parts: ["sidebar", "results"] });
  }

  static #onOpenSheet(event, target) {
    const uuid = target.closest("[data-uuid]")?.dataset.uuid ?? this.selected?.uuid;
    if (uuid) this.#openSheet(uuid);
  }

  /** Import the selected entry into the world (Items/Actors/Journal directory). */
  static async #onImportEntry(event, target) {
    const uuid = target.closest("[data-uuid]")?.dataset.uuid ?? this.selected?.uuid;
    if (!uuid) return;
    const doc = await fromUuid(uuid);
    if (!doc) return;
    const collection = game.collections.get(doc.documentName);
    const created = await collection.importFromCompendium(doc.compendium, doc.id, {}, { renderSheet: true });
    if (created) ui.notifications.info(game.i18n.format("RQGCB.Browser.Imported", { name: created.name }));
  }

  static #onResetFilters() {
    const type = this.filters.type;
    this.filters = { ...CompendiumBrowser.defaultFilters(), type };
    this.limit = PAGE_SIZE;
    this.render({ parts: ["sidebar", "results"] });
  }

  static async #onRefreshIndex() {
    await this.loadIndex(true);
    this.render();
  }

  static #onShowMore() {
    this.limit += PAGE_SIZE;
    this.render({ parts: ["results"] });
  }

  static #onSortBy(event, target) {
    const key = target.dataset.key;
    this.sort = { key, dir: this.sort.key === key ? -this.sort.dir : 1 };
    this.render({ parts: ["results"] });
  }

  _onClose(options) {
    super._onClose(options);
  }
}
