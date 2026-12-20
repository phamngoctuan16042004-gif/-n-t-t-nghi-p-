
// ==========================================
// PCB VISION - FRONTEND SCRIPT
// ==========================================


// ==========================================
// HAM HO TRO
// ==========================================

function getElement(id) {
    return document.getElementById(id);
}


function setText(id, value) {

    const element = getElement(id);

    if (element) {
        element.textContent = value;
    }

}


function escapeHTML(value) {

    return String(value ?? "").replace(
        /[&<>"']/g,
        function (character) {

            const entities = {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#39;"
            };

            return entities[character];

        }
    );

}


// ==========================================
// DIEU HUONG TAB
// ==========================================

function setupTabs() {

    const buttons = document.querySelectorAll(
        ".nav-item"
    );

    buttons.forEach(button => {

        button.addEventListener("click", function () {

            const tabName = this.dataset.tab;

            document.querySelectorAll(
                ".nav-item"
            ).forEach(item => {

                item.classList.remove("active");

            });

            document.querySelectorAll(
                ".tab-content"
            ).forEach(item => {

                item.classList.remove("active");

            });

            this.classList.add("active");

            const selectedTab = getElement(tabName);

            if (selectedTab) {

                selectedTab.classList.add("active");

            }

            if (tabName === "history") {

                loadHistory();

            }

            if (tabName === "overview") {

                loadStatistics();
                loadStatus();

            }

        });

    });

}


// ==========================================
// DU LIEU NHAN DIEN YOLO
// ==========================================

async function loadDetection() {

    try {

        const response = await fetch(
            "/api/detection",
            { cache: "no-store" }
        );

        if (!response.ok) {

            throw new Error("Khong lay duoc du lieu");

        }

        const data = await response.json();

        const counts = data.counts || {};

        const G = Number(counts.G || 0);
        const C = Number(counts.C || 0);
        const D = Number(counts.D || 0);
        const T = Number(counts.T || 0);

        setText("countG", G);
        setText("countC", C);
        setText("countD", D);
        setText("countT", T);

        setText(
            "confidence",
            Number(data.confidence || 0).toFixed(1) + "%"
        );

        setText(
            "fps",
            (data.fps || 0) + " FPS"
        );

        setText(
            "overviewFPS",
            data.fps || 0
        );

        const classes = data.classes || [];

        setText(
            "detectedClasses",
            classes.length > 0
                ? classes.join(", ")
                : "Chưa phát hiện linh kiện"
        );

        const result = data.pcb_type || "CHUA PHAT HIEN";

        setText(
            "currentResult",
            result
        );

        const resultBox = getElement("resultBox");

        if (resultBox) {

            resultBox.classList.remove(
                "type1",
                "type2"
            );

            if (result === "LOAI 1") {

                resultBox.classList.add("type1");

            }

            if (result === "LOAI 2") {

                resultBox.classList.add("type2");

            }

        }

    } catch (error) {

        console.error(
            "Loi nhan dien:",
            error
        );

    }

}


// ==========================================
// TRANG THAI SERVER VA CAMERA
// ==========================================

async function loadStatus() {

    try {

        const response = await fetch(
            "/api/status",
            { cache: "no-store" }
        );

        if (!response.ok) {

            throw new Error("Server khong phan hoi");

        }

        const data = await response.json();

        const serverReady = data.server === true;
        const cameraReady = data.camera === true;

        setText(
            "serverStatus",
            serverReady
                ? "SERVER ĐANG HOẠT ĐỘNG"
                : "SERVER KHÔNG HOẠT ĐỘNG"
        );

        const serverDot = getElement("serverDot");

        if (serverDot) {

            serverDot.style.backgroundColor =
                serverReady ? "#22c55e" : "#ef4444";

        }

        setText(
            "overviewServer",
            serverReady
                ? "Đang hoạt động"
                : "Không hoạt động"
        );

        setText(
            "overviewCamera",
            cameraReady
                ? "Đang hoạt động"
                : "Không kết nối"
        );

        setText(
            "cameraStatus",
            cameraReady
                ? "Camera đang hoạt động"
                : "Không kết nối camera"
        );

    } catch (error) {

        setText(
            "serverStatus",
            "MẤT KẾT NỐI"
        );

        setText(
            "overviewServer",
            "Không kết nối"
        );

        setText(
            "overviewCamera",
            "Không kết nối"
        );

        console.error(
            "Loi trang thai:",
            error
        );

    }

}


// ==========================================
// THONG KE DATABASE
// ==========================================

async function loadStatistics() {

    try {

        const response = await fetch(
            "/api/statistics",
            { cache: "no-store" }
        );

        if (!response.ok) {

            throw new Error("Loi thong ke");

        }

        const data = await response.json();

        setText("totalPCB", data.total || 0);
        setText("type1", data.type1 || 0);
        setText("type2", data.type2 || 0);

        const classes = data.classes || {};

        setText("overviewG", classes.G || 0);
        setText("overviewC", classes.C || 0);
        setText("overviewD", classes.D || 0);
        setText("overviewT", classes.T || 0);

    } catch (error) {

        console.error(
            "Loi thong ke:",
            error
        );

    }

}


// ==========================================
// LICH SU NHAN DIEN
// ==========================================

async function loadHistory() {

    const table = getElement("historyTable");

    if (!table) {
        return;
    }

    try {

        const response = await fetch(
            "/api/history",
            { cache: "no-store" }
        );

        if (!response.ok) {

            throw new Error("Khong tai duoc lich su");

        }

        const history = await response.json();

        setText(
            "historyCount",
            history.length
        );

        if (history.length === 0) {

            table.innerHTML = `
                <tr>
                    <td colspan="9">
                        Chưa có dữ liệu
                    </td>
                </tr>
            `;

            return;

        }

        table.innerHTML = history.map(item => {

            const isType1 = item.pcb_type === "LOAI 1";

            const typeClass = isType1
                ? "type1-badge"
                : "type2-badge";

            let imageHTML = `
                <span class="no-image">
                    Không có ảnh
                </span>
            `;

            if (item.image_path) {

                const filename = encodeURIComponent(
                    String(item.image_path)
                );

                imageHTML = `
                    <a
                        class="image-link"
                        href="/captured_errors/${filename}"
                        target="_blank"
                        rel="noopener noreferrer"
                    >
                        Xem ảnh
                    </a>
                `;

            }

            return `
                <tr>

                    <td>${escapeHTML(item.id)}</td>

                    <td>${escapeHTML(item.timestamp)}</td>

                    <td>${escapeHTML(item.class_g)}</td>

                    <td>${escapeHTML(item.class_c)}</td>

                    <td>${escapeHTML(item.class_d)}</td>

                    <td>${escapeHTML(item.class_t)}</td>

                    <td>
                        <span class="${typeClass}">
                            ${escapeHTML(item.pcb_type)}
                        </span>
                    </td>

                    <td>
                        ${Number(item.confidence || 0).toFixed(1)}%
                    </td>

                    <td>
                        ${imageHTML}
                    </td>

                </tr>
            `;

        }).join("");

    } catch (error) {

        console.error(
            "Loi lich su:",
            error
        );

        table.innerHTML = `
            <tr>
                <td colspan="9">
                    Không thể tải lịch sử
                </td>
            </tr>
        `;

    }

}


// ==========================================
// XOA LICH SU
// ==========================================

function setupDeleteHistory() {

    const button = getElement(
        "deleteHistoryBtn"
    );

    if (!button) {
        return;
    }

    button.addEventListener(
        "click",
        async function () {

            const confirmed = window.confirm(
                "Bạn có chắc chắn muốn xóa toàn bộ lịch sử và ảnh PCB đã lưu?"
            );

            if (!confirmed) {
                return;
            }

            button.disabled = true;

            try {

                const response = await fetch(
                    "/api/history/delete",
                    {
                        method: "POST"
                    }
                );

                const data = await response.json();

                if (!response.ok || !data.success) {

                    throw new Error(
                        data.message || "Khong the xoa lich su"
                    );

                }

                await loadHistory();

                await loadStatistics();

                alert(
                    "Đã xóa toàn bộ lịch sử thành công!"
                );

            } catch (error) {

                alert(
                    "Lỗi xóa lịch sử: " + error.message
                );

            } finally {

                button.disabled = false;

            }

        }
    );

}


// ==========================================
// KHOI DONG
// ==========================================

document.addEventListener(
    "DOMContentLoaded",
    function () {

        console.log(
            "PCB VISION DA KHOI DONG"
        );

        setupTabs();

        setupDeleteHistory();

        loadDetection();
        loadStatus();
        loadStatistics();
        loadHistory();

        setInterval(
            loadDetection,
            500
        );

        setInterval(
            loadStatus,
            2000
        );

        setInterval(
            loadStatistics,
            3000
        );

    }
);
