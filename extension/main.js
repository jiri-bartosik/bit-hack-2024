// Adds a "NÁVŠTĚVNOST" button to the pool cards on starez.cz/nase-sportoviste
// that opens the attendance prediction of that pool in a modal.

// URL of the frontend (sapka/), e.g. the Vite dev server.
// Change it to the https URL of the deployed app, starez.cz is served over
// https and an http URL would be blocked there as mixed content.
const APP_URL = "http://localhost:5173";

// Text in the heading of a card on starez.cz -> pool ID in the app
// (sapka/src/helpers/pools.ts). Must not match other cards such as
// "Beachvolejbal Riviéra" or "Bruslení za Lužánkami".
const POOL_IDS = {
    "Kohoutovice": 0,
    "Bazény Lužánky": 1,
    "Ponávka": 2,
    "Koupaliště Riviéra": 3,
    "Koupaliště Zábrdovice": 4,
};

function poolIdOf(card) {
    const heading = card.querySelector("h3");
    if (heading === null) return null;
    const text = heading.textContent.replace(/\s+/g, " ");
    const name = Object.keys(POOL_IDS).find((poolName) => text.includes(poolName));
    return name === undefined ? null : POOL_IDS[name];
}

function createModal() {
    const modal = document.createElement("div");
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    modal.setAttribute("aria-label", "Návštěvnost bazénu");
    Object.assign(modal.style, {
        display: "none",
        position: "fixed",
        zIndex: "10000",
        inset: "0",
        backgroundColor: "rgba(30, 30, 30, 0.5)",
    });

    const iframe = document.createElement("iframe");
    iframe.title = "Předpověď návštěvnosti bazénu";
    Object.assign(iframe.style, {
        position: "absolute",
        left: "50%",
        top: "50%",
        transform: "translate(-50%, -50%)",
        width: "80%",
        height: "80%",
        border: "none",
        borderRadius: "10px",
        backgroundColor: "white",
    });

    const closeButton = document.createElement("button");
    closeButton.type = "button";
    closeButton.textContent = "Zavřít";
    Object.assign(closeButton.style, {
        position: "absolute",
        top: "max(4px, calc(10% - 44px))",
        right: "10%",
        padding: "6px 14px",
        border: "none",
        borderRadius: "5px",
        backgroundColor: "white",
        cursor: "pointer",
    });

    const close = () => {
        modal.style.display = "none";
        iframe.src = "about:blank";
    };
    modal.addEventListener("click", close);
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") close();
    });

    modal.append(closeButton, iframe);
    document.body.appendChild(modal);

    return (poolId) => {
        iframe.src = `${APP_URL}/${poolId}`;
        modal.style.display = "block";
        closeButton.focus();
    };
}

const openPool = createModal();

document.querySelectorAll("#portal-areas .grid > div.item").forEach((card) => {
    const poolId = poolIdOf(card);
    const originalButton = card.querySelector("a.button-main");
    if (poolId === null || originalButton === null) return;

    const button = document.createElement("a");
    button.classList.add("button-main");
    button.href = `${APP_URL}/${poolId}`;
    button.textContent = "NÁVŠTĚVNOST";
    button.addEventListener("click", (event) => {
        event.preventDefault();
        openPool(poolId);
    });

    const wrapper = document.createElement("div");
    Object.assign(wrapper.style, {
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        width: "100%",
        marginTop: "auto",
    });
    wrapper.append(originalButton, button);
    card.appendChild(wrapper);
});
