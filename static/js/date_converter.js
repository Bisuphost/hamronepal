(function () {
    var COPIED_FEEDBACK_MS = 1600;

    function copyText(text) {
        if (navigator.clipboard && window.isSecureContext) {
            return navigator.clipboard.writeText(text);
        }
        return new Promise(function (resolve, reject) {
            var area = document.createElement("textarea");
            area.value = text;
            area.setAttribute("readonly", "");
            area.style.position = "fixed";
            area.style.opacity = "0";
            document.body.appendChild(area);
            area.select();
            try {
                if (document.execCommand("copy")) {
                    resolve();
                } else {
                    reject(new Error("copy failed"));
                }
            } catch (error) {
                reject(error);
            } finally {
                document.body.removeChild(area);
            }
        });
    }

    document.addEventListener("click", function (event) {
        var button = event.target.closest("[data-date-copy]");
        if (!button) {
            return;
        }
        var label = button.querySelector("[data-date-copy-label]");
        var original = label.textContent;
        copyText(button.dataset.copyValue).then(function () {
            label.textContent = button.dataset.copiedLabel;
            setTimeout(function () {
                label.textContent = original;
            }, COPIED_FEEDBACK_MS);
        });
    });
})();
