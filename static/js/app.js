const setupComposer = () => {
    const textarea = document.getElementById("message-text");
    const fileInput = document.getElementById("data-file");
    const filePill = document.getElementById("selected-file-pill");
    const thread = document.getElementById("chat-thread");

    if (textarea) {
        const resize = () => {
            textarea.style.height = "auto";
            textarea.style.height = `${Math.min(textarea.scrollHeight, 200)}px`;
        };

        resize();
        textarea.addEventListener("input", resize);

        document.querySelectorAll("[data-prompt]").forEach((button) => {
            button.addEventListener("click", () => {
                textarea.value = button.dataset.prompt || "";
                textarea.focus();
                resize();
            });
        });
    }

    if (fileInput && filePill) {
        const syncFilePill = () => {
            const file = fileInput.files?.[0];
            if (!file) {
                filePill.hidden = true;
                filePill.textContent = "";
                return;
            }

            filePill.hidden = false;
            filePill.textContent = `Выбрано: ${file.name}`;
        };

        fileInput.addEventListener("change", syncFilePill);
        syncFilePill();
    }

    if (thread) {
        thread.scrollTop = thread.scrollHeight;
    }
};

const toggleLoader = (show) => {
    const globalLoader = document.getElementById("global-loader");
    if (!globalLoader) {
        return;
    }
    globalLoader.style.display = show ? "inline-flex" : "none";
};

/** Визуализация этапов обработки запроса (пока ждём ответ HTMX). */
let pipelineTimers = [];
let pipelineRequestSeq = 0;

const clearPipelineTimers = () => {
    pipelineTimers.forEach((id) => clearTimeout(id));
    pipelineTimers = [];
};

const resetPipelineSteps = (root) => {
    if (!root) {
        return;
    }
    root.querySelectorAll(".request-pipeline__step").forEach((step) => {
        step.classList.remove("is-active", "is-done");
    });
};

const setPipelineActiveStep = (root, index) => {
    if (!root) {
        return;
    }
    const steps = root.querySelectorAll(".request-pipeline__step");
    steps.forEach((step, i) => {
        step.classList.toggle("is-done", i < index);
        step.classList.toggle("is-active", i === index);
    });
};

const markPipelineAllDone = (root) => {
    if (!root) {
        return;
    }
    root.querySelectorAll(".request-pipeline__step").forEach((step) => {
        step.classList.remove("is-active");
        step.classList.add("is-done");
    });
};

const shouldShowRequestPipeline = (elt) => {
    if (!elt || !elt.closest) {
        return false;
    }
    const shell = elt.closest("#page-shell");
    if (!shell || !document.getElementById("request-pipeline")) {
        return false;
    }
    const post = elt.getAttribute("hx-post") || "";
    return post.includes("/chat/");
};

const startRequestPipeline = (evt) => {
    const elt = evt.detail?.elt;
    if (!shouldShowRequestPipeline(elt)) {
        return;
    }
    const root = document.getElementById("request-pipeline");
    if (!root) {
        return;
    }
    clearPipelineTimers();
    pipelineRequestSeq += 1;
    const runId = pipelineRequestSeq;
    root.hidden = false;
    root.setAttribute("aria-busy", "true");
    resetPipelineSteps(root);
    setPipelineActiveStep(root, 0);

    const delays = [420, 950, 1700];
    delays.forEach((ms, i) => {
        pipelineTimers.push(
            window.setTimeout(() => {
                if (runId !== pipelineRequestSeq) {
                    return;
                }
                const live = document.getElementById("request-pipeline");
                if (live && !live.hidden) {
                    setPipelineActiveStep(live, i + 1);
                }
            }, ms),
        );
    });
};

const finishRequestPipeline = () => {
    clearPipelineTimers();
    pipelineRequestSeq += 1;
    const root = document.getElementById("request-pipeline");
    if (!root || root.hidden) {
        return;
    }
    markPipelineAllDone(root);
    root.setAttribute("aria-busy", "false");
    window.setTimeout(() => {
        const live = document.getElementById("request-pipeline");
        if (live) {
            live.hidden = true;
            resetPipelineSteps(live);
        }
    }, 380);
};

document.addEventListener("DOMContentLoaded", () => {
    setupComposer();

    document.body.addEventListener("htmx:beforeRequest", (evt) => {
        toggleLoader(true);
        startRequestPipeline(evt);
    });
    document.body.addEventListener("htmx:afterRequest", () => {
        toggleLoader(false);
        finishRequestPipeline();
    });
    document.body.addEventListener("htmx:afterSwap", () => {
        toggleLoader(false);
        pipelineRequestSeq += 1;
        clearPipelineTimers();
        setupComposer();
    });
});
