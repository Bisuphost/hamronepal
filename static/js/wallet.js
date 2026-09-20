(function () {
    var REVEAL_TIMEOUT_MS = 30000;
    var COPIED_FEEDBACK_MS = 1600;
    var hideTimers = new WeakMap();

    function isRevealed(secret) {
        var full = secret.querySelector("[data-wallet-full]");
        return Boolean(full) && !full.hidden;
    }

    function setRevealed(secret, revealed) {
        var masked = secret.querySelector("[data-wallet-masked]");
        var full = secret.querySelector("[data-wallet-full]");
        var toggle = secret.querySelector("[data-wallet-reveal]");
        if (!masked || !full || !toggle) {
            return;
        }
        masked.hidden = revealed;
        full.hidden = !revealed;
        toggle.setAttribute("aria-pressed", revealed ? "true" : "false");
        toggle.querySelector("[data-wallet-reveal-label]").textContent = revealed
            ? toggle.dataset.hideLabel
            : toggle.dataset.showLabel;
        toggle.querySelector("[data-wallet-icon-show]").hidden = revealed;
        toggle.querySelector("[data-wallet-icon-hide]").hidden = !revealed;

        clearTimeout(hideTimers.get(secret));
        if (revealed) {
            hideTimers.set(
                secret,
                setTimeout(function () {
                    setRevealed(secret, false);
                }, REVEAL_TIMEOUT_MS)
            );
        }
    }

    function hideAllSecrets() {
        document.querySelectorAll("[data-wallet-secret]").forEach(function (secret) {
            if (isRevealed(secret)) {
                setRevealed(secret, false);
            }
        });
    }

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

    function flashCopied(button) {
        var label = button.querySelector("[data-wallet-copy-label]");
        var original = label.textContent;
        label.textContent = button.dataset.copiedLabel;
        setTimeout(function () {
            label.textContent = original;
        }, COPIED_FEEDBACK_MS);
    }

    document.addEventListener("click", function (event) {
        var revealButton = event.target.closest("[data-wallet-reveal]");
        if (revealButton) {
            var secret = revealButton.closest("[data-wallet-secret]");
            setRevealed(secret, !isRevealed(secret));
            return;
        }

        var copyButton = event.target.closest("[data-wallet-copy]");
        if (copyButton) {
            var container = copyButton.closest("[data-wallet-secret]");
            var value = container.querySelector("[data-wallet-full]").textContent.trim();
            copyText(value).then(function () {
                flashCopied(copyButton);
            });
        }
    });

    document.addEventListener("visibilitychange", function () {
        if (document.hidden) {
            hideAllSecrets();
        }
    });

    document.addEventListener(
        "toggle",
        function (event) {
            var card = event.target;
            if (!card.matches || !card.matches("details[data-wallet-quick-card]") || !card.open) {
                return;
            }
            document.querySelectorAll("details[data-wallet-quick-card][open]").forEach(function (other) {
                if (other !== card) {
                    other.open = false;
                }
            });
            hideAllSecrets();
        },
        true
    );

    document.addEventListener("change", function (event) {
        var input = event.target;
        if (!input.matches || !input.matches("[data-wallet-file-input]")) {
            return;
        }
        var target = document.querySelector("[data-wallet-file-name]");
        if (target && input.files.length) {
            target.textContent = input.files[0].name;
        }
    });
})();
