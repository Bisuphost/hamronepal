document.addEventListener("DOMContentLoaded", () => {
    const maps = document.querySelectorAll("[data-nepal-map]");

    maps.forEach((map) => {
        const pins = map.querySelectorAll("[data-map-pin]");

        function closeAll() {
            map.querySelectorAll("[data-map-popover]").forEach((popover) => {
                popover.hidden = true;
            });
            pins.forEach((pin) => pin.setAttribute("aria-expanded", "false"));
        }

        pins.forEach((pin) => {
            const popover = pin.parentElement.querySelector("[data-map-popover]");
            if (!popover) return;

            pin.addEventListener("click", (event) => {
                event.preventDefault();
                const wasOpen = !popover.hidden;
                closeAll();
                if (!wasOpen) {
                    popover.hidden = false;
                    pin.setAttribute("aria-expanded", "true");
                }
            });
        });

        document.addEventListener("click", (event) => {
            if (!map.contains(event.target)) closeAll();
        });

        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape") {
                const openPin = map.querySelector('[aria-expanded="true"]');
                closeAll();
                openPin?.focus();
            }
        });
    });
});
