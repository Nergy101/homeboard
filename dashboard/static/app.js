/* homeboard dashboard — vanilla port of the vibe design mockup, wired to the FastAPI. */
"use strict";

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* ---------------- icons (inline stroke SVGs) ---------------- */
const I = (path) =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`;
const ICONS = {
  rotate: I('<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>'),
  external: I('<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><path d="M15 3h6v6"/><path d="M10 14 21 3"/>'),
  up: I('<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>'),
  down: I('<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>'),
  download: I('<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>'),
  check: I('<path d="M20 6 9 17l-5-5"/>'),
  grid: I('<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>'),
  layers: I('<path d="m12 2 10 6-10 6L2 8z"/><path d="m2 14 10 6 10-6"/>'),
  checklist: I('<path d="m3 7 2 2 4-4"/><path d="m3 17 2 2 4-4"/><path d="M13 6h8"/><path d="M13 12h8"/><path d="M13 18h8"/>'),
  server: I('<rect x="2" y="3" width="20" height="7" rx="2"/><rect x="2" y="14" width="20" height="7" rx="2"/><path d="M6 6.5h.01"/><path d="M6 17.5h.01"/>'),
  gauge: I('<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>'),
  temp: I('<path d="M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0Z"/>'),
  shield: I('<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1 1 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>'),
  chart: I('<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="m19 9-5 5-4-4-3 3"/>'),
  clock: I('<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>'),
  wrench: I('<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>'),
};

/* ---------------- brand logos (from the design mockup) ---------------- */
const LOGOS = {
  rpi: `<svg viewBox="0 0 274.072 350" xmlns="http://www.w3.org/2000/svg"><path d="M74.19.005c-1.77.055-3.676.708-5.838 2.415C63.057.377 57.922-.332 53.33 3.826c-7.091-.919-9.395.978-11.141 3.194-1.557-.032-11.648-1.6-16.275 5.303-11.629-1.376-15.305 6.841-11.141 14.502-2.375 3.677-4.836 7.309.718 14.319-1.965 3.904-.747 8.139 3.882 13.265-1.222 5.488 1.18 9.36 5.486 12.378-.806 7.51 6.887 11.876 9.184 13.433.882 4.376 2.72 8.505 11.507 10.789 1.449 6.521 6.73 7.648 11.844 9.017-16.901 9.824-31.396 22.75-31.297 54.466l-2.476 4.417c-19.379 11.785-36.815 49.664-9.55 80.453 1.781 9.637 4.768 16.56 7.427 24.221 3.978 30.873 29.937 45.328 36.783 47.037C68.315 318.26 79 325.512 93.46 330.591c13.631 14.06 28.399 19.417 43.247 19.408.218 0 .439.003.657 0 14.849.009 29.616-5.349 43.248-19.408 14.459-5.079 25.146-12.331 35.179-19.974 6.847-1.709 32.806-16.164 36.783-47.037 2.659-7.661 5.646-14.584 7.427-24.221 27.265-30.791 9.83-68.672-9.551-80.458l-2.479-4.416c.098-31.713-14.396-44.64-31.297-54.466 5.113-1.369 10.395-2.495 11.843-9.017 8.786-2.284 10.626-6.413 11.507-10.789 2.297-1.556 9.99-5.922 9.185-13.433 4.306-3.018 6.708-6.89 5.485-12.378 4.629-5.125 5.848-9.36 3.883-13.265 5.555-7.006 3.09-10.639.719-14.316 4.161-7.662.488-15.878-11.145-14.502-4.627-6.903-14.715-5.335-16.275-5.303-1.746-2.215-4.049-4.113-11.139-3.194-4.593-4.157-9.727-3.448-15.023-1.406-6.289-4.962-10.45-.984-15.203.52-7.614-2.488-9.355.92-13.096 2.308-8.304-1.754-10.827 2.065-14.808 6.098l-4.63-.092c-12.524 7.381-18.746 22.41-20.952 30.135-2.207-7.727-8.414-22.756-20.936-30.135l-4.63.092c-3.986-4.032-6.509-7.852-14.813-6.098C92.907 3.858 91.17.45 83.552 2.938c-3.12-.987-5.989-3.039-9.368-2.934l.006.001z"/><path fill="#BC1142" fill-rule="evenodd" d="M177.65 253.658v-.391c-.119-20.27-18.029-36.609-40.01-36.5-21.979.101-39.709 16.621-39.59 36.891v.39c.11 20.271 18.03 36.61 40.01 36.5 21.981-.1 39.701-16.62 39.59-36.89zm-62.83-104.84c-16.489-10.811-40.26-3.83-53.079 15.57-12.83 19.41-9.86 43.9 6.64 54.7 16.49 10.811 40.25 3.84 53.08-15.57 12.82-19.411 9.85-43.9-6.641-54.7zm44.511-1.961c-16.49 10.811-19.47 35.301-6.64 54.702 12.819 19.41 36.59 26.379 53.08 15.58 16.489-10.811 19.459-35.301 6.64-54.702-12.83-19.41-36.591-26.379-53.08-15.58zM32.392 166.478c-29.54 16.87-24.41 54.411-8.471 67.23 14.49 6.431 26.28-72 8.471-67.23zm205.769-.98c-17.81-4.77-6.011 73.67 8.47 67.231 15.939-12.811 21.07-50.361-8.47-67.231zm-60.5-58.4c-11.32 1.9 54.25 59.16 55.26 46.38 1.04-33.32-24.53-51.57-55.26-46.38zm-84.9-.98c-30.729-5.19-56.289 13.069-55.26 46.39 1.01 12.769 66.58-44.49 55.26-46.39zm44.139-7.77c-18.34-.48-35.939 13.61-35.979 21.78-.05 9.931 14.5 20.101 36.11 20.351 22.06.16 36.14-8.131 36.21-18.381.079-11.61-20.07-23.931-36.341-23.75zm1.121 203.6c-15.891-.39-40.261 6.37-39.961 15.03-.25 5.91 19.131 22.959 38.9 22.109 19.09.33 38.811-16.699 38.55-24.23-.039-7.759-21.499-13.599-37.489-12.909zm-59.06-45.969c-13.061-15.16-30.029-24.201-41.02-17.51-7.351 5.59-8.69 24.619 1.77 43.319 15.51 22.29 37.34 24.521 46.33 19.101 9.5-7.101 4.311-31.201-7.08-44.91zm115.84-4.361c-12.32 14.43-19.17 40.75-10.189 49.22 8.59 6.59 31.649 5.67 48.689-17.97 12.37-15.88 8.221-42.39 1.16-49.431-10.5-8.119-25.561 2.271-39.66 18.181z" clip-rule="evenodd"/><path fill="#75A928" fill-rule="evenodd" d="M49.247 32.48c25.851 8.78 49.17 20.491 68.71 36.6 22.939-10.85 7.12-38.21-4.07-49.07-.57 2.87-1.209 4.68-1.949 5.22-3.641-3.97-6.621-8.03-11.311-11.85-.02 2.24 1.11 4.68-1.68 6.46-2.52-3.449-5.92-6.51-10.44-9.11 2.181 3.81.38 4.96-.79 6.54-3.449-3-6.729-6.04-13.09-8.4 1.74 2.15 4.17 4.25 1.59 6.72-3.55-2.25-7.119-4.5-15.56-6.1 1.899 2.15 5.84 4.3 3.45 6.46-4.461-1.73-9.391-2.99-14.851-3.72 2.61 2.19 4.79 4.32 2.65 6.01-4.771-1.49-11.34-3.49-17.77-1.76l4.07 4.15c.45.56-9.52.43-16.09.53 2.4 3.39 4.84 6.65 6.27 12.47-.65.67-3.91.29-6.98 0 3.15 6.73 8.62 8.43 9.9 11.31-1.93 1.48-4.6 1.1-7.52.09 2.27 4.75 7.03 8 10.79 11.85-.95.681-2.61 1.091-6.54.62 3.47 3.74 7.67 7.17 12.64 10.25-.88 1.04-3.91.99-6.72 1.061 4.51 4.479 10.3 6.799 15.74 9.729-2.71 1.88-4.65 1.44-6.72 1.41 3.839 3.21 10.38 4.88 16.44 6.81-1.149 1.82-2.3 2.32-4.771 2.83 6.42 3.61 15.621 1.96 18.211 3.801-.62 1.81-2.391 2.989-4.51 3.979 10.34.61 38.609-.38 44.029-22.101C101.796 63.46 82.476 49.61 49.247 32.48zm176.309 0c-33.219 17.13-52.539 30.98-63.119 42.79 5.42 21.721 33.689 22.711 44.029 22.101-2.119-.99-3.889-2.17-4.51-3.979 2.59-1.151 11.791-.19 18.211-3.801-2.471-.51-3.621-1.01-4.771-2.83 6.061-1.93 12.642-3.6 16.441-6.81-2.07.03-4.01.47-6.721-1.41 5.439-2.931 11.23-5.25 15.74-9.729-2.811-.07-5.84-.021-6.721-1.061 4.971-3.08 9.17-6.51 12.641-10.25-3.93.471-5.59.061-6.539-.62 3.76-3.851 8.52-7.1 10.789-11.85-2.92 1.01-5.59 1.39-7.52-.09 1.279-2.88 6.75-4.58 9.9-11.31-3.07.29-6.33.67-6.98 0 1.43-5.82 3.879-9.09 6.279-12.47-6.58-.1-16.549.03-16.1-.53l4.07-4.16c-6.42-1.73-13 .28-17.77 1.77-2.141-1.69.039-3.83 2.648-6.01-5.459.73-10.389 1.98-14.85 3.71-2.379-2.15 1.551-4.3 3.451-6.45-8.441 1.6-12.012 3.85-15.561 6.1-2.58-2.47-.15-4.57 1.59-6.72-6.359 2.36-9.641 5.4-13.09 8.4-1.17-1.58-2.971-2.971-.791-6.54-4.52 2.6-7.92 5.67-10.43 9.1-2.799-1.729-1.67-4.21-1.68-6.45-4.699 3.82-7.68 7.68-11.32 11.85-.73-.54-1.379-2.35-1.949-5.22-11.189 10.86-27.01 38.221-4.061 49.07 19.524-16.11 42.844-27.821 68.694-36.601z" clip-rule="evenodd"/></svg>`,
  docker: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="#008fe2"><path d="M13.98 11.08h2.12a.19.19 0 0 0 .19-.19V9.01a.19.19 0 0 0-.19-.19h-2.12a.18.18 0 0 0-.18.18v1.9c0 .1.08.18.18.18m-2.95-5.43h2.12a.19.19 0 0 0 .18-.19V3.57a.19.19 0 0 0-.18-.18h-2.12a.18.18 0 0 0-.19.18v1.9c0 .1.09.18.19.18m0 2.71h2.12a.19.19 0 0 0 .18-.18V6.29a.19.19 0 0 0-.18-.18h-2.12a.18.18 0 0 0-.19.18v1.89c0 .1.09.18.19.18m-2.93 0h2.12a.19.19 0 0 0 .18-.18V6.29a.19.19 0 0 0-.18-.18H8.1a.18.18 0 0 0-.18.18v1.89c0 .1.08.18.18.18m-2.96 0h2.11a.19.19 0 0 0 .19-.18V6.29a.19.19 0 0 0-.19-.18H5.14a.19.19 0 0 0-.19.18v1.89c0 .1.08.18.18.18m5.89 2.72h2.12a.19.19 0 0 0 .18-.19V9.01a.19.19 0 0 0-.18-.19h-2.12a.18.18 0 0 0-.19.18v1.9c0 .1.09.18.19.18m-2.93 0h2.12a.18.18 0 0 0 .18-.19V9.01a.18.18 0 0 0-.18-.19H8.1a.18.18 0 0 0-.18.18v1.9c0 .1.08.18.18.18m-2.96 0h2.11a.19.19 0 0 0 .19-.19V9.01a.19.19 0 0 0-.18-.19H5.14a.19.19 0 0 0-.19.19v1.88c0 .1.08.19.19.19m-2.92 0h2.12a.18.18 0 0 0 .18-.19V9.01a.18.18 0 0 0-.18-.19H2.22a.18.18 0 0 0-.19.18v1.9c0 .1.08.18.18.19.18m21.54-1.19c-.06-.05-.67-.51-1.95-.51-.34 0-.68.03-1.01.09a3.77 3.77 0 0 0-1.72-2.57l-.34-.2-.23.33a4.6 4.6 0 0 0-.6 1.43c-.24.97-.1 1.88.4 2.66a4.7 4.7 0 0 1-1.75.42H.76a.75.75 0 0 0-.76.75 11.38 11.38 0 0 0 .7 4.06 6.03 6.03 0 0 0 2.4 3.12c1.18.73 3.1 1.14 5.28 1.14.98 0 1.96-.08 2.93-.26a12.25 12.25 0 0 0 3.82-1.4 10.5 10.5 0 0 0 2.61-2.13c1.25-1.42 2-3 2.55-4.4h.23c1.37 0 2.21-.55 2.68-1 .3-.3.55-.66.7-1.06l.1-.28Z"/></svg>`,
  plex: `<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path fill="currentColor" d="M3.987 8.409c-.96 0-1.587.28-2.12.933v-.72H0v8.88s.038.018.127.037c.138.03.821.187 1.331-.249.441-.377.542-.814.542-1.318v-1.283c.533.573 1.147.813 2 .813 1.84 0 3.253-1.493 3.253-3.48 0-2.12-1.36-3.613-3.266-3.613Zm16.748 5.595.406.591c.391.614.894.906 1.492.908.621-.012 1.064-.562 1.226-.755 0 0-.307-.27-.686-.72-.517-.614-1.214-1.755-1.24-1.803l-1.198 1.779Zm-3.205-1.955c0-2.08-1.52-3.64-3.52-3.64s-3.467 1.587-3.467 3.573a3.48 3.48 0 0 0 3.507 3.52c1.413 0 2.626-.84 3.253-2.293h-2.04l-.093.093c-.427.4-.72.533-1.227.533-.787 0-1.373-.506-1.453-1.266h4.986c.04-.214.054-.307.054-.52Zm-7.671-.219c0 .769.11 1.701.868 2.722l.056.069c-.306.526-.742.88-1.248.88-.399 0-.814-.211-1.138-.579a2.177 2.177 0 0 1-.538-1.441V6.409H9.86l-.001 5.421Zm9.283 3.46h-2.39l2.247-3.332-2.247-3.335h2.39l2.248 3.335-2.248 3.332Zm1.593-1.286Zm-17.162-.342c-.933 0-1.68-.773-1.68-1.72s.76-1.666 1.68-1.666c.92 0 1.68.733 1.68 1.68 0 .946-.733 1.706-1.68 1.706Zm18.361-1.974L24 8.622h-2.391l-.87 1.293 1.195 1.773Zm-9.404-.466c.16-.706.72-1.133 1.493-1.133.773 0 1.373.467 1.507 1.133h-3Z"/></svg>`,
  pihole: `<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path fill="currentColor" d="M4.344 0c.238 4.792 3.256 7.056 6.252 7.376.165-1.692-4.319-5.6-4.319-5.6-.008-.011.009-.025.019-.014 0 0 4.648 4.01 5.423 5.645 2.762-.15 5.196-1.947 5-4.912 0 0-4.12-.613-5 4.618C11.48 2.753 8.993 0 4.344 0zM12 7.682v.002a3.68 3.68 0 0 0-2.591 1.077L4.94 13.227a3.683 3.683 0 0 0-.86 1.356 3.31 3.31 0 0 0-.237 1.255A3.681 3.681 0 0 0 4.92 18.45l4.464 4.466a3.69 3.69 0 0 0 2.251 1.06l.002.001c.093.01.187.015.28.017l-.1-.008c.06.003.117.009.177.009l-.077-.001L12 24l-.004-.005a3.68 3.68 0 0 0 2.61-1.077l4.469-4.465a3.683 3.683 0 0 0 1.006-1.888l.012-.063a3.682 3.682 0 0 0 .057-.541l.003-.061c0-.017.003-.05.004-.06h-.002a3.683 3.683 0 0 0-1.077-2.607l-4.466-4.468a3.694 3.694 0 0 0-1.564-.927l-.07-.02a3.43 3.43 0 0 0-.946-.133L12 7.682zm3.165 3.357c.023 1.748-1.33 3.078-1.33 4.806.164 2.227 1.733 3.207 3.266 3.146-.035.003-.068.007-.104.009-1.847.135-3.209-1.326-5.002-1.326-2.23.164-3.21 1.736-3.147 3.27l-.008-.104c-.133-1.847 1.328-3.21 1.328-5.002-.173-2.32-1.867-3.284-3.46-3.132.1-.011.203-.021.31-.027 1.847-.133 3.209 1.328 5.002 1.328 2.082-.155 3.074-1.536 3.145-2.968z"/></svg>`,
  ha: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240"><path fill="#F2F4F9" d="M240 224.762c0 8.25-6.75 15-15 15H15c-8.25 0-15-6.75-15-15v-90c0-8.25 4.77-19.769 10.61-25.609l98.78-98.78c5.83-5.83 15.38-5.83 21.21 0l98.79 98.789c5.83 5.83 10.61 17.36 10.61 25.61v90-.01Z"/><path fill="#18BCF2" d="m229.39 109.153-98.78-98.78c-5.83-5.83-15.38-5.83-21.21 0l-98.79 98.78C4.78 114.983 0 126.512 0 134.762v90c0 8.25 6.75 15 15 15h92.27l-40.63-40.63c-2.09.72-4.32 1.13-6.64 1.13-11.3 0-20.5-9.2-20.5-20.5s9.2-20.5 20.5-20.5 20.5 9.2 20.5 20.5c0 2.33-.41 4.56-1.13 6.65l31.63 31.63v-115.88c-6.8-3.34-11.5-10.32-11.5-18.39 0-11.3 9.2-20.5 20.5-20.5s20.5 9.2 20.5 20.5c0 8.07-4.7 15.05-11.5 18.39v81.27l31.46-31.46c-.62-1.96-.96-4.04-.96-6.2 0-11.3 9.2-20.5 20.5-20.5s20.5 9.2 20.5 20.5-9.2 20.5-20.5 20.5c-2.5 0-4.88-.47-7.09-1.29L129 208.892v30.88h96c8.25 0 15-6.75 15-15v-90c0-8.25-4.77-19.77-10.61-25.61v-.009Z"/></svg>`,
};
const brand = (svg, cls = "") =>
  `<span class="inline-flex ${cls}" style="width:100%;height:100%">${svg.replace("<svg ", '<svg style="width:100%;height:100%" ')}</span>`;

/* ---------------- api ---------------- */
async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(body.detail || r.statusText), { status: r.status });
  return body;
}

let toastTimer = null;
function toast(msg, isError = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast" + (isError ? " error" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.add("hidden"), 3200);
}

/* ---------------- state ---------------- */
const S = {
  system: null, services: [], containers: [], stacks: [], steps: [],
  pihole: null, piholeSummary: null,
  logStep: null, logLines: [], workingStacks: new Set(), restarting: new Set(),
};

const SERVICE_DEFS = [
  { id: "plex", name: "Plex", logo: LOGOS.plex, color: "#f59e0b", port: 32400, path: "/web" },
  { id: "pihole", name: "Pi-hole", logo: LOGOS.pihole, color: "#f87171", port: 8080, path: "/admin" },
  { id: "homeassistant", name: "Home Assistant", logo: LOGOS.ha, color: "", port: 8123, path: "" },
  { id: "samba", name: "Samba NAS", icon: "server", port: 445, path: null },
];
const STACK_LOGOS = { pihole: LOGOS.pihole, plex: LOGOS.plex, homeassistant: LOGOS.ha, docker: LOGOS.docker };

const pill = (tone, inner) => `<span class="pill ${tone}">${inner}</span>`;
const dot = (state) =>
  `<span class="dot ${state === "up" || state === "running" ? "up" : state === "down" || state === "exited" || state === "stopped" ? "down" : "working"}"></span>`;
const btn = (label, attrs = "", tone = "ghost") =>
  `<button class="btn ${tone}" ${attrs}>${label}</button>`;

/* ---------------- header + stats ---------------- */
function renderHeader() {
  $("#brand-logo").innerHTML = brand(LOGOS.rpi);
  $("#refresh-btn").innerHTML = `${ICONS.rotate} Refresh`;
  const s = S.system;
  if (!s) { $("#host-pill-text").textContent = "…"; $("#host-sub").textContent = "loading…"; return; }
  const host = s.hostname || "piserver", ip = s.ip || location.hostname;
  $("#host-pill-text").textContent = `${host} · ${ip}`;
  $("#host-sub").textContent =
    `up ${s.uptime || "?"} · swarm ${s.swarm || "unknown"} · 1 node`;
}

function statCard(label, icon, valueHtml, barPct, barColor, foot) {
  return `<div class="card card-pad">
    <div class="stat-label"><span>${label}</span><span style="display:inline-flex">${icon}</span></div>
    <div class="stat-value">${valueHtml}</div>
    <div class="bar mt-2"><div style="width:${Math.max(0, Math.min(100, barPct))}%;background:${barColor}"></div></div>
    <div class="subtle stat-foot">${foot}</div>
  </div>`;
}

function renderStats() {
  const s = S.system;
  if (!s) { $("#stat-strip").innerHTML = ""; return; }
  const tankUsed = s.tank_total_gb - s.tank_free_gb;
  const tankPct = s.tank_total_gb ? (tankUsed / s.tank_total_gb) * 100 : 0;
  const ramPct = s.ram_total_gb ? (s.ram_used_gb / s.ram_total_gb) * 100 : 0;
  const tempPct = s.cpu_temp_c != null ? s.cpu_temp_c / 0.85 : 0;
  const running = S.containers.filter((c) => c.state === "running").length;
  const ph = S.pihole;
  const fourth = ph
    ? statCard("Pi-hole today", `<span class="text-emerald">${ICONS.shield}</span>`,
        `${ph.block_pct}%`, Math.min(100, ph.block_pct * 4), "#10b981",
        `${ph.total_blocked.toLocaleString()} blocked · :8080/admin`)
    : statCard("Containers", `<span class="text-emerald">${ICONS.shield}</span>`,
        `${running}<span class="unit"> / ${S.containers.length} running</span>`,
        S.containers.length ? (running / S.containers.length) * 100 : 0, "#10b981",
        "GET /api/containers");
  $("#stat-strip").innerHTML = [
    statCard("CPU temp", `<span class="text-rose">${ICONS.temp}</span>`,
      s.cpu_temp_c != null ? `${s.cpu_temp_c.toFixed(1)}°C` : "—", tempPct, "#f43f5e",
      "thermal_zone0 · GET /api/system"),
    statCard("Tank storage", `<span class="text-sky">${ICONS.server}</span>`,
      `${tankUsed.toFixed(0)}<span class="unit"> / ${s.tank_total_gb} GB</span>`, tankPct, "#0ea5e9",
      `${s.tank_free_gb} GB free · /mnt/tank`),
    statCard("Memory", `<span class="text-violet">${ICONS.gauge}</span>`,
      s.ram_total_gb ? `${s.ram_used_gb}<span class="unit"> / ${s.ram_total_gb} GB</span>` : "—",
      ramPct, "#8b5cf6", "containers + host"),
    fourth,
  ].join("");
}

/* ---------------- overview ---------------- */
function renderServices() {
  const grid = $("#services-grid");
  grid.innerHTML = SERVICE_DEFS.map((def) => {
    const live = S.services.find((x) => x.id === def.id);
    const state = S.restarting.has(def.id) ? "restarting" : live ? live.state : "unknown";
    const shown = state === "restarting" ? "restarting…"
      : def.id === "samba" ? `port ${def.port} · \\\\${S.system?.hostname || "piserver"}\\tank`
      : `port ${def.port} · :${def.port}${def.path}`;
    const iconHtml = def.logo
      ? `<span style="color:${def.color || "inherit"}">${brand(def.logo)}</span>`
      : `<span class="text-zinc">${ICONS[def.icon]}</span>`;
    return `<div class="tile">
      <div class="tile-info">
        <div class="tile-icon">${iconHtml}</div>
        <div>
          <div class="tile-name">${def.name} ${dot(state === "running" || state === "up" ? "up" : state === "restarting" ? "working" : "down")}</div>
          <div class="subtle tile-sub">${shown}</div>
        </div>
      </div>
      <div class="tile-actions">
        ${btn(ICONS.external, `data-open="${def.id}" title="open"`)}
        ${btn(ICONS.rotate, `data-restart-svc="${def.id}" title="restart"`)}
      </div>
    </div>`;
  }).join("");
}

function renderPiholeChart() {
  const el = $("#pihole-chart");
  $("#pihole-chart-title").innerHTML = `<span class="text-emerald">${ICONS.chart}</span> Pi-hole · last 24h`;
  const ph = S.pihole;
  if (!ph || !ph.points || !ph.points.length) {
    $("#pihole-chart-foot").textContent =
      "Pi-hole API on the Pi serves this chart; shows “no data” if unreachable";
    el.innerHTML = `<div style="font-family:var(--mono);font-size:.75rem;color:#52525b;padding-top:4rem;text-align:center">
      no data — Pi-hole history API not reachable (GET /api/pihole24h)</div>`;
    return;
  }
  $("#pihole-chart-foot").textContent =
    `${ph.total_queries.toLocaleString()} queries · ${ph.total_blocked.toLocaleString()} blocked (${ph.block_pct}%) · GET /api/pihole24h`;

  const W = Math.max(320, el.clientWidth || 600), H = 208;
  const padL = 36, padR = 8, padT = 8, padB = 20;
  const iw = W - padL - padR, ih = H - padT - padB;
  const pts = ph.points, n = pts.length;
  const ymax = Math.max(...pts.map((p) => p.queries)) * 1.1;
  const x = (i) => padL + (i / (n - 1)) * iw;
  const y = (v) => padT + ih - (v / ymax) * ih;

  const area = (key, color, gid) => {
    const line = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p[key]).toFixed(1)}`).join(" ");
    return `<path d="${line} L${x(n - 1).toFixed(1)},${padT + ih} L${padL},${padT + ih} Z" fill="url(#${gid})"/>
            <path d="${line}" fill="none" stroke="${color}" stroke-width="2"/>`;
  };
  const gridY = [0.25, 0.5, 0.75, 1].map((f) => {
    const gy = padT + ih - f * ih;
    return `<line x1="${padL}" x2="${W - padR}" y1="${gy}" y2="${gy}" stroke="#27272a" stroke-dasharray="3 3"/>
            <text x="${padL - 6}" y="${gy + 3}" fill="#71717a" font-size="10" text-anchor="end">${Math.round(ymax * f).toLocaleString()}</text>`;
  }).join("");
  const gridX = pts.filter((_, i) => i % 4 === 0).map((p, k) => {
    const i = pts.indexOf(p);
    return `<text x="${x(i)}" y="${H - 6}" fill="#71717a" font-size="10" text-anchor="middle">${p.h}</text>`;
  }).join("");

  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" preserveAspectRatio="none" style="display:block">
    <defs>
      <linearGradient id="gq" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#0ea5e9" stop-opacity="0.45"/><stop offset="100%" stop-color="#0ea5e9" stop-opacity="0.03"/>
      </linearGradient>
      <linearGradient id="gb" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#10b981" stop-opacity="0.55"/><stop offset="100%" stop-color="#10b981" stop-opacity="0.05"/>
      </linearGradient>
    </defs>
    ${gridY}${gridX}
    ${area("queries", "#0ea5e9", "gq")}
    ${area("blocked", "#10b981", "gb")}
  </svg>`;
}

function renderSystemCard() {
  $("#system-title").innerHTML = `<span class="text-zinc">${ICONS.server}</span> System`;
  const s = S.system;
  const rows = s ? [
    ["Host", s.hostname || "?"], ["IP", s.ip || "?"], ["OS", "Raspberry Pi OS 64-bit"],
    ["Swarm", `${s.swarm || "unknown"}${s.swarm === "active" ? " (1 manager)" : ""}`,],
    ["Uptime", s.uptime || "?"], ["DNS clients", "all LAN devices"],
  ] : [];
  $("#system-kv").innerHTML = rows.map(([k, v]) =>
    `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("");
}

function renderPiholeSummary() {
  const card = $("#pihole-card");
  $("#pihole-title").innerHTML = `<span class="text-rose">${brand(LOGOS.pihole)}</span> Pi-hole`;
  const p = S.piholeSummary;
  if (!p) {
    $("#pihole-kv").innerHTML = "";
    $("#pihole-top").innerHTML = "";
    card.querySelector(".subtle.mt-3.mb-3").textContent = "";
    card.lastElementChild.textContent = "GET /api/pihole/summary · no data (Pi-hole API unreachable)";
    return;
  }
  $("#pihole-kv").innerHTML = [
    ["Status", p.status],
    ["Queries today", p.dns_queries_today.toLocaleString()],
    ["Blocked today", `${p.ads_blocked_today.toLocaleString()} (${p.ads_percentage_today}%)`],
    ["Domains on blocklist", p.domains_being_blocked.toLocaleString()],
    ["Clients", `${p.clients_active} active · ${p.clients_ever} ever`],
  ].map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("");
  $("#pihole-top").innerHTML = p.top_blocked.slice(0, 5).map((d) =>
    `<li><span class="subtle" style="min-width:3.5rem;text-align:right">${d.count.toLocaleString()}</span> ${esc(d.domain)}</li>`).join("");
}

function renderMaintenance() {
  $("#maint-title").innerHTML = `<span class="text-amber">${ICONS.wrench}</span> Maintenance`;
  $("#maint-actions").innerHTML = [
    btn("Update all images", 'data-maint="update"', "primary"),
    btn(`${ICONS.download} Backup appdata`, 'data-maint="backup"'),
    btn("Prune", 'data-maint="prune"'),
  ].join("");
  const last = S.steps.find((s) => s.id === "10")?.last_run;
  $("#maint-foot").textContent = last?.finished_at
    ? `last run: ${last.status || "?"} · ${new Date(last.finished_at).toLocaleString()}`
    : "never run";
}

function renderNextUp() {
  $("#nextup-title").innerHTML = `<span class="text-sky">${ICONS.clock}</span> Next up`;
  const done = S.steps.filter((s) => s.status === "done").length;
  const allDone = S.steps.length > 0 && done === S.steps.length;
  $("#nextup-list").innerHTML = [
    allDone
      ? `<li><span class="text-emerald">${ICONS.check}</span> All setup steps done</li>`
      : `<li><span style="height:.875rem;width:.875rem;border-radius:999px;border:1px solid #52525b;display:inline-block"></span> ${S.steps.length - done} setup step(s) pending</li>`,
    `<li><span style="height:.875rem;width:.875rem;border-radius:999px;border:1px solid #52525b;display:inline-block"></span> Run weekly maintenance (step 10)</li>`,
    `<li><span style="height:.875rem;width:.875rem;border-radius:999px;border:1px solid #52525b;display:inline-block"></span> Add a worker Pi to swarm</li>`,
  ].join("");
}

/* ---------------- setup tab ---------------- */
function stepPill(status) {
  if (status === "done") return pill("green", `${ICONS.check} done`);
  if (status === "running") return pill("amber", "running…");
  if (status === "failed") return pill("red", "failed");
  if (status === "skipped") return pill("amber", "skipped");
  return pill("zinc", "pending");
}

function renderSteps() {
  const list = $("#steps-list");
  const done = S.steps.filter((s) => s.status === "done").length;
  $("#steps-progress").style.width = `${S.steps.length ? (done / S.steps.length) * 100 : 0}%`;
  $("#steps-count").textContent = `${done}/${S.steps.length}`;
  $("#run-all-btn").disabled = S.steps.every((s) => s.status === "done");
  list.innerHTML = S.steps.map((s) => {
    const last = s.last_run?.finished_at
      ? `last: ${s.last_run.status || ""} ${new Date(s.last_run.finished_at).toLocaleString()}`
      : "never run";
    const actions = s.actions.length
      ? s.actions.map((a) => btn(esc(a), `data-run="${s.id}" data-action="${a}"`)).join("")
      : btn(s.status === "done" ? "re-run" : "run", `data-run="${s.id}"`);
    return `<li class="step-row ${s.status === "running" ? "running" : ""}">
      <span class="step-id">${s.id}</span>
      <div class="step-body">
        <div class="step-title">${esc(s.title)} ${s.confirm ? pill("red", "destructive") : ""}</div>
        <div class="step-desc">${esc(s.desc)}</div>
      </div>
      <span class="subtle">${last}</span>
      ${stepPill(s.status)}
      <div class="tile-actions">${actions} ${btn("log", `data-log="${s.id}"`)}</div>
    </li>`;
  }).join("");
}

async function runStep(id, action = null) {
  const step = S.steps.find((s) => s.id === id);
  if (!step) return;
  if (step.confirm && !$("#confirm-destructive").checked) {
    toast("Destructive step: tick 'allow destructive' first", true);
    return;
  }
  try {
    const q = new URLSearchParams();
    if (action) q.set("action", action);
    if (step.confirm) q.set("confirm", "true");
    await api(`/api/steps/${id}/run?${q}`, { method: "POST" });
    toast(`Step ${id} started`);
    S.logStep = id; S.logLines = [];
    refreshAll();
  } catch (e) { toast(e.message, true); }
}

/* ---------------- log ---------------- */
async function refreshLog() {
  if (!S.logStep) return;
  try {
    const d = await api(`/api/steps/${S.logStep}`);
    const lines = (d.log || "").split("\n");
    S.logLines = lines.slice(-200);
    renderLog();
    if (d.running) setTimeout(refreshLog, 1500);
  } catch { /* step may have finished; next poll of steps will resync */ }
}
function renderLog() {
  $("#log-title").textContent = S.logStep
    ? `step ${S.logStep} output · tail -f`
    : "step output · tail -f";
  const body = $("#log-body");
  if (!S.logStep || !S.logLines.length) {
    body.innerHTML = `<div class="dim">$ waiting… press “run” on a step to stream its output here (GET /api/steps/{id})</div>`;
    return;
  }
  body.innerHTML = S.logLines.map((l) => {
    const cls = l.startsWith("$") || l.includes("[exit code") ? "cmd"
      : l.includes("✔") || l.includes("ok") ? "ok" : "";
    return `<div class="${cls}">${esc(l)}</div>`;
  }).join("");
  body.scrollTop = body.scrollHeight;
}

/* ---------------- stacks & containers ---------------- */
function stackLogo(name) {
  const key = Object.keys(STACK_LOGOS).find((k) => name.includes(k));
  if (key) return brand(STACK_LOGOS[key]);
  return `<span class="avatar">${esc(name.slice(0, 2))}</span>`;
}

function renderStacks() {
  $("#stacks-title").innerHTML = `<span class="text-rose">${ICONS.layers}</span> Compose stacks`;
  const grid = $("#stacks-grid");
  if (!S.stacks.length) {
    grid.innerHTML = `<div class="subtle">No stacks in /opt/piserver/stacks yet — add them and run step 09.</div>`;
    return;
  }
  grid.innerHTML = S.stacks.map((s) => {
    const count = S.containers.filter((c) => c.project === s.name).length;
    const working = S.workingStacks.has(s.name);
    const status = working ? pill("amber", "working…")
      : s.running ? pill("green", `${dot("up")} running`)
      : pill("zinc", `${dot("down")} stopped`);
    return `<div class="stack-card">
      <div class="stack-head">
        <div class="tile-info">
          <div class="tile-icon">${stackLogo(s.name)}</div>
          <div class="min-w-0">
            <div class="tile-name" style="font-weight:500">${esc(s.name)}</div>
            <div class="subtle">${count} container${count === 1 ? "" : "s"}</div>
          </div>
        </div>
        ${status}
      </div>
      <div class="stack-actions">
        ${!s.running ? btn(`${ICONS.up} up`, `data-stack="${esc(s.name)}" data-action="up"`, "primary") : ""}
        ${btn(`${ICONS.rotate} restart`, `data-stack="${esc(s.name)}" data-action="restart"`, "ghost")}
        ${btn(`${ICONS.download} pull`, `data-stack="${esc(s.name)}" data-action="pull"`, "ghost")}
        ${s.running ? btn(`${ICONS.down} down`, `data-stack="${esc(s.name)}" data-action="down"`, "danger") : ""}
      </div>
    </div>`;
  }).join("");
  // disable buttons for working/stopped states
  $$("#stacks-grid [data-stack]").forEach((b) => {
    const name = b.dataset.stack, action = b.dataset.action;
    const st = S.stacks.find((x) => x.name === name);
    if (S.workingStacks.has(name) || (action !== "up" && action !== "down" && !st?.running) ||
        (action === "down" && !st?.running)) b.disabled = true;
    if (action === "up" && st?.running) b.disabled = true;
  });
}

async function stackAction(name, action) {
  S.workingStacks.add(name);
  renderStacks();
  try {
    const r = await api(`/api/stacks/${encodeURIComponent(name)}/${action}`, { method: "POST" });
    toast(r.ok ? `${name}: ${action} done` : `${name}: ${action} failed`, !r.ok);
  } catch (e) { toast(e.message, true); }
  S.workingStacks.delete(name);
  refreshAll();
}

function renderContainers() {
  $("#containers-title").innerHTML = `${brand(LOGOS.docker)} Containers`;
  const grid = $("#containers-grid");
  if (!S.containers.length) {
    grid.innerHTML = `<div class="subtle">No containers (or docker not reachable).</div>`;
    return;
  }
  grid.innerHTML = S.containers.map((c) => {
    const running = c.state === "running";
    return `<div class="tile" style="padding:.5rem .75rem">
      <div class="tile-info" style="min-width:0">
        <div>
          <div class="tile-name">${dot(running ? "up" : "down")} <span class="tile-sub" style="font-weight:500">${esc(c.name)}</span></div>
          <div class="subtle tile-sub">${esc(c.image)}</div>
        </div>
      </div>
      ${pill(running ? "sky" : "zinc", esc(c.state))}
    </div>`;
  }).join("");
}

/* ---------------- refresh ---------------- */
async function refreshAll() {
  try {
    const [system, services, containers, stacks, steps, pihole, piholeSummary] = await Promise.all([
      api("/api/system"), api("/api/services"), api("/api/containers"),
      api("/api/stacks"), api("/api/steps"),
      api("/api/pihole24h").catch(() => null),
      api("/api/pihole/summary").catch(() => null),
    ]);
    S.system = system; S.services = services; S.containers = containers;
    S.stacks = stacks; S.steps = steps; S.pihole = pihole; S.piholeSummary = piholeSummary;
  } catch (e) {
    toast(`API unreachable: ${e.message}`, true);
    return;
  }
  renderHeader(); renderStats(); renderServices(); renderPiholeChart();
  renderSystemCard(); renderPiholeSummary(); renderMaintenance(); renderNextUp();
  renderSteps(); renderStacks(); renderContainers();
  refreshLog();
}

/* ---------------- tabs ---------------- */
$$(".tab-btn").forEach((b) => {
  b.addEventListener("click", () => {
    $$(".tab-btn").forEach((x) => x.classList.toggle("active", x === b));
    $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${b.dataset.tab}`));
  });
});
$("#tabs-list").children[0].innerHTML = `${ICONS.grid} Overview`;
$("#tabs-list").children[1].innerHTML = `${ICONS.checklist} Setup`;
$("#tabs-list").children[2].innerHTML = `${ICONS.layers} Stacks & containers`;

/* ---------------- events ---------------- */
$("#refresh-btn").addEventListener("click", () => { refreshAll(); toast("Refreshed (GET /api/system, /api/containers …)"); });
$("#run-all-btn").addEventListener("click", async () => {
  const confirm = $("#confirm-destructive").checked;
  try {
    await api(`/api/steps/run-all?confirm=${confirm}`, { method: "POST" });
    toast("Running all pending steps…");
    refreshAll();
  } catch (e) { toast(e.message, true); }
});
$("#log-clear").addEventListener("click", () => { S.logStep = null; S.logLines = []; renderLog(); });

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b || b.disabled) return;
  if (b.dataset.run) runStep(b.dataset.run, b.dataset.action || null);
  else if (b.dataset.log) { S.logStep = b.dataset.log; S.logLines = []; refreshLog(); renderLog(); }
  else if (b.dataset.stack) stackAction(b.dataset.stack, b.dataset.action);
  else if (b.dataset.maint) runStep("10", b.dataset.maint);
  else if (b.dataset.restartSvc) {
    S.restarting.add(b.dataset.restartSvc);
    renderServices();
    api(`/api/services/${b.dataset.restartSvc}/restart`, { method: "POST" })
      .then((r) => { toast(r.ok ? `${b.dataset.restartSvc} restarted` : `${b.dataset.restartSvc} restart failed`, !r.ok); })
      .catch((err) => toast(err.message, true))
      .finally(() => { S.restarting.delete(b.dataset.restartSvc); refreshAll(); });
  } else if (b.dataset.open) {
    const def = SERVICE_DEFS.find((d) => d.id === b.dataset.open);
    const host = location.hostname;
    if (def.id === "samba") { toast(`\\\\${host}\\tank`); return; }
    window.open(`http://${host}:${def.port}${def.path}`, "_blank");
  }
});

/* ---------------- boot ---------------- */
refreshAll();
setInterval(refreshAll, 2500);
