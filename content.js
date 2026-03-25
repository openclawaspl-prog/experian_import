// Angular reactive form filler — types char by char via execCommand
window.__typeIntoAngular = async function(selector, text) {
  text = text || "";
  const el = document.querySelector(selector);
  if (!el) return "ERROR: " + selector + " not found";
  el.focus();
  await new Promise(r => setTimeout(r, 300));
  el.select();
  document.execCommand("delete", false, null);
  await new Promise(r => setTimeout(r, 100));
  for (const char of text) {
    document.execCommand("insertText", false, char);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    await new Promise(r => setTimeout(r, 60));
  }
  
  // Fallback to strict setter to guarantee Angular bindings
  const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
  s.call(el, text);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));

  await new Promise(r => setTimeout(r, 200));
  el.dispatchEvent(new Event("blur", { bubbles: true }));
  return "OK: " + selector + " len=" + el.value.length;
};
console.log("Experian content script ready");
