// Send assigned shortcuts only to the foreground Onshape document.
(() => {
  const endpoint = "wss://127.51.68.120:8181/buttons";
  let socket, retry, generation = 0;
  const special = {
    Escape:["Escape",27], Delete:["Delete",46], Return:["Enter",13],
    Space:[" ",32], Tab:["Tab",9], BackSpace:["Backspace",8],
    Left:["ArrowLeft",37], Up:["ArrowUp",38], Right:["ArrowRight",39], Down:["ArrowDown",40],
    slash:["/",191], minus:["-",189], equal:["=",187], period:[".",190], comma:[",",188]
  };

  function active() {
    return location.origin === "https://cad.onshape.com" &&
      location.pathname.startsWith("/documents/") && document.hasFocus() && !document.hidden;
  }

  function dispatch(chord, mods) {
    const target = document.activeElement || document.body;
    if (!active() || !target || target.isContentEditable ||
        target.closest("input, textarea, select, [role=textbox], [role=dialog], [aria-modal=true]")) return false;
    const parts = chord.split("+");
    const token = parts.pop();
    const held = new Set([...parts, ...mods]);
    if ([...held].some(m => !["Ctrl","Shift","Alt"].includes(m))) return false;
    let code, key, number;
    if (/^[A-Z0-9]$/.test(token)) {
      code = (/\d/.test(token) ? "Digit" : "Key") + token;
      key = held.has("Shift") ? token : token.toLowerCase();
      number = token.charCodeAt(0);
    } else if (/^F([1-9]|1[012])$/.test(token)) {
      key = code = token;
      number = 111 + Number(token.slice(1));
    } else if (Object.hasOwn(special, token)) {
      [key, number] = special[token];
      code = ({slash:"Slash", minus:"Minus", equal:"Equal", period:"Period", comma:"Comma",
               Space:"Space"})[token] || key;
      if (token === "slash" && held.has("Shift")) key = "?";
    } else return false;

    const options = {key, code, bubbles:true, cancelable:true, composed:true,
      ctrlKey:held.has("Ctrl"), shiftKey:held.has("Shift"), altKey:held.has("Alt")};
    for (const type of ["keydown", "keyup"]) {
      const event = new KeyboardEvent(type, options);
      Object.defineProperties(event, {keyCode:{value:number}, which:{value:number}});
      target.dispatchEvent(event);
    }
    return true;
  }

  function close() {
    generation++;
    clearTimeout(retry);
    if (socket) socket.close();
    socket = null;
  }

  function connect() {
    if (!active() || socket) return;
    const connection = new WebSocket(endpoint, "spacemouse.keys");
    socket = connection;
    connection.onmessage = async ({data}) => {
      if (socket !== connection || !active()) return;
      let message;
      try { message = JSON.parse(data); } catch { return; }
      const {steps, mods} = message || {};
      if (!Array.isArray(steps) || steps.length > 4 || !Array.isArray(mods)) return;
      const id = ++generation;
      for (const chord of steps) {
        if (id !== generation || typeof chord !== "string" || !dispatch(chord, mods)) break;
        await new Promise(resolve => setTimeout(resolve, 120));
      }
    };
    connection.onclose = () => {
      if (socket !== connection) return;
      socket = null;
      retry = setTimeout(connect, 4000);
    };
  }

  window.addEventListener("blur", close);
  window.addEventListener("pagehide", close);
  window.addEventListener("focus", connect);
  window.addEventListener("pageshow", connect);
  document.addEventListener("visibilitychange", () => active() ? connect() : close());
  connect();
})();
