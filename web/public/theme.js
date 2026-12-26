// Applied before the page draws, so dark mode never flashes white. (A file, because the page's security policy blocks inline scripts.)
try { var t = localStorage.getItem("theme") || "system"; if (t === "dark" || (t === "system" && matchMedia("(prefers-color-scheme: dark)").matches)) document.documentElement.classList.add("dark") } catch (e) {}
