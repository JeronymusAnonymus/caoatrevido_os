const fs=require("fs");const assert=require("assert");
const h=fs.readFileSync("site/memorias.html","utf8");
for(const x of ["300 views","Wrapped 2026","Recap 2026","Launcher 3.1.8","data-en","não screenshots"])assert(h.includes(x),x);
assert(fs.readFileSync("site/index.html","utf8").includes("memorias.html"));
assert(fs.readFileSync("site/app/index.html","utf8").includes("../memorias.html"));
assert(fs.readFileSync("site/app/sw.js","utf8").includes("cao-app-v47"));
console.log("test-memorias OK");
