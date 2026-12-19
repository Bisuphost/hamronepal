(function () {
    function step(input, delta) {
        var min = input.min !== "" ? parseInt(input.min, 10) : -Infinity;
        var max = input.max !== "" ? parseInt(input.max, 10) : Infinity;
        var current = parseInt(input.value, 10);
        if (isNaN(current)) {
            current = min !== -Infinity ? min : 0;
        }
        var next = Math.min(max, Math.max(min, current + delta));
        if (next !== current) {
            input.value = next;
            input.dispatchEvent(new Event("input", { bubbles: true }));
            input.dispatchEvent(new Event("change", { bubbles: true }));
        }
    }

    document.addEventListener("click", function (event) {
        var decButton = event.target.closest("[data-stepper-dec]");
        var incButton = event.target.closest("[data-stepper-inc]");
        var button = decButton || incButton;
        if (!button) {
            return;
        }
        var wrapper = button.closest("[data-stepper]");
        var input = wrapper && wrapper.querySelector("[data-stepper-input]");
        if (!input) {
            return;
        }
        step(input, decButton ? -1 : 1);
    });
})();
