/** The dashboard's entry point: the panels are wired once the document is parsed. */
import * as dashboard from "./dashboard.js";
import * as notes from "./notes.js";
document.addEventListener("DOMContentLoaded", () => {
    dashboard.bind();
    notes.bind();
    void dashboard.load();
    void notes.show();
});
