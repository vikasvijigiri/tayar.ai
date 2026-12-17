// ruleid: tayar-js-eval
eval("1+1");
// ok: tayar-js-eval
Number("1");
// ruleid: tayar-js-function
new Function("return 1");
// ok: tayar-js-function
(() => 1)();
// ruleid: tayar-js-http
fetch("http://example.invalid");
// ok: tayar-js-http
fetch("https://example.invalid");
