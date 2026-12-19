(function () {
    function fireChange(el) {
        el.dispatchEvent(new Event("change", { bubbles: true }));
    }

    document.addEventListener("click", function (event) {
        var amountButton = event.target.closest("[data-currency-amount]");
        if (amountButton) {
            var amountInput = document.getElementById("currency-amount");
            amountInput.value = amountButton.dataset.currencyAmount;
            fireChange(amountInput);
            return;
        }

        var swapButton = event.target.closest("[data-currency-swap]");
        if (swapButton) {
            var dirInput = document.getElementById("currency-dir");
            var resultBox = document.querySelector("#currency-converter-result [data-currency-result-value]");
            var amount = document.getElementById("currency-amount");
            if (resultBox && resultBox.dataset.currencyResultValue) {
                amount.value = resultBox.dataset.currencyResultValue;
            }
            dirInput.value = dirInput.value === "to_npr" ? "from_npr" : "to_npr";
            fireChange(amount);
        }
    });
})();
