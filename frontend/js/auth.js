["access_token", "token", "student_id", "student_name", "student_profile"].forEach(key => localStorage.removeItem(key));
/* ==========================================
   AcadAI Advisor - Shared Authentication
   ========================================== */

const API_URL = "https://acad-ai-backend-6494.onrender.com";

const pendingProfileReads = new Map();

function authenticatedFetch(input, options = {}) {
    const url = new URL(input, window.location.href);
    if (url.origin !== new URL(API_URL).origin) {
        throw new Error("Unexpected API origin");
    }
    const headers = new Headers(options.headers || {});
    const token = sessionStorage.getItem("access_token");
    if (token) headers.set("Authorization", "Bearer " + token);
    const request = () => fetch(url.href, {...options, headers, redirect: "error"});
    // Coalesce only identical, default GET profile reads while in flight.
    // No persistent cache, no mutation retries, no cross-token sharing.
    if (Object.keys(options).length === 0 &&
        /^\/(?:auth\/profile|students)\/[^/]+$/.test(url.pathname)) {
        const key = JSON.stringify([url.href, token]);
        let pending = pendingProfileReads.get(key);
        if (!pending) {
            pending = request().finally(() => pendingProfileReads.delete(key));
            pendingProfileReads.set(key, pending);
        }
        return pending.then(response => response.clone());
    }
    return request();
}

const STUDENT_ID = sessionStorage.getItem("student_id");

const DEFAULT_AVATAR =
    "https://ui-avatars.com/api/?name=Student&background=e0e7ff&color=4f46e5&size=128";

// ==========================================
// REQUIRE LOGIN
// ==========================================

function requireLogin() {
    if (!STUDENT_ID || !sessionStorage.getItem("access_token")) {
        window.location.href = "login.html";
        return false;
    }

    return true;
}

// ==========================================
// DEFAULT PROFILE PICTURE
// ==========================================

function setDefaultProfilePicture() {
    document.querySelectorAll(".student-profile-image").forEach(
        function (image) {
            image.src = DEFAULT_AVATAR;
        }
    );
}

// ==========================================
// LOAD STUDENT PROFILE
// ==========================================

async function loadStudentProfile() {
    if (!STUDENT_ID) return;

    try {
        const response = await authenticatedFetch(
            `${API_URL}/auth/profile/${encodeURIComponent(STUDENT_ID)}`
        );

        if (!response.ok) {
            console.error("Unable to load profile:", response.status);
            return;
        }

        const profile = await response.json();

        // Support APIs that return either a direct profile
        // or a profile object nested inside another object.
        const studentProfile = profile.profile || profile;

        // ------------------------------------------
        // PROFILE PICTURE
        // ------------------------------------------

        const picture =
            studentProfile.profile_picture ||
            studentProfile.profilePicture ||
            studentProfile.avatar_url ||
            studentProfile.avatar;

        document.querySelectorAll(".student-profile-image").forEach(
            function (image) {
                image.onerror = function () {
                    this.onerror = null;
                    this.src = DEFAULT_AVATAR;
                };

                if (picture) {
                    const pictureUrl = String(picture).trim();

                    if (
                        pictureUrl.startsWith("https://") ||
                        pictureUrl.startsWith("http://")
                    ) {
                        // Cloudinary URL or another absolute image URL.
                        image.src = pictureUrl;
                    } else {
                        // Backward compatibility for relative image paths.
                        image.src =
                            API_URL +
                            (pictureUrl.startsWith("/")
                                ? pictureUrl
                                : "/" + pictureUrl);
                    }
                } else {
                    image.src = DEFAULT_AVATAR;
                }
            }
        );

        // ------------------------------------------
        // STUDENT NAME
        // ------------------------------------------

        const nameCandidates = [
            studentProfile.full_name,
            studentProfile.name,
            studentProfile.student_name,
            studentProfile.username,
            profile.full_name,
            profile.name
        ];

        const studentName = nameCandidates.find(function (value) {
            return (
                typeof value === "string" &&
                value.trim() !== "" &&
                value.trim().toLowerCase() !== "student"
            );
        });

        if (studentName) {
            const cleanName = studentName.trim();

            // Update all supported name locations.
            document.querySelectorAll(
                ".student-name, #sidebar-student-name, #mobile-menu-student-name"
            ).forEach(function (element) {
                element.textContent = cleanName;
            });

            // Keep the name available to other frontend pages.
            sessionStorage.setItem("student_name", cleanName);

            try {
                const cachedProfile = JSON.parse(
                    sessionStorage.getItem("student_profile") || "{}"
                );

                cachedProfile.name = cleanName;
                cachedProfile.full_name = cleanName;

                sessionStorage.setItem("student_profile",
                    JSON.stringify(cachedProfile)
                );
            } catch (error) {
                console.warn("Could not cache student name:", error);
            }
        }

        // ------------------------------------------
        // STUDENT ID
        // ------------------------------------------

        const studentId =
            studentProfile.student_id || STUDENT_ID;

        document.querySelectorAll(
            ".student-id, #student-id"
        ).forEach(function (element) {
            if (studentId) {
                element.textContent = studentId;
            }
        });

        // ------------------------------------------
        // EMAIL
        // ------------------------------------------

        document.querySelectorAll(".student-email").forEach(
            function (element) {
                if (studentProfile.email) {
                    element.textContent = studentProfile.email;
                }
            }
        );

        // ------------------------------------------
        // DEPARTMENT
        // ------------------------------------------

        document.querySelectorAll(".student-department").forEach(
            function (element) {
                if (studentProfile.department) {
                    element.textContent = studentProfile.department;
                }
            }
        );

        // ------------------------------------------
        // YEAR
        // ------------------------------------------

        document.querySelectorAll(".student-year").forEach(
            function (element) {
                if (studentProfile.year) {
                    element.textContent = studentProfile.year;
                }
            }
        );

    } catch (error) {
        console.error("Unable to load student profile:", error);
    }
}

// ==========================================
// LOGOUT
// ==========================================

async function logout() {
    const token = sessionStorage.getItem("access_token");
    if (token && STUDENT_ID) {
        try {
            const response = await authenticatedFetch(`${API_URL}/auth/logout/${encodeURIComponent(STUDENT_ID)}`, {method:"POST", signal: AbortSignal.timeout(8000)});
            if (!response.ok && response.status !== 401) throw new Error("Revocation failed");
        } catch (_) { alert("Server logout could not be confirmed. Local sign-in will be cleared."); }
    }
    sessionStorage.removeItem("student_id");
    sessionStorage.removeItem("student_profile");
    sessionStorage.removeItem("student_name");
    sessionStorage.removeItem("token");
    sessionStorage.removeItem("access_token");

    window.location.href = "login.html";
}

// ==========================================
// DELETE ACCOUNT
// ==========================================

async function deleteAccount() {
    if (!STUDENT_ID) {
        alert("No logged-in student found.");
        return;
    }

    const confirmed = confirm(
        "Are you sure you want to permanently delete your account? This action cannot be undone."
    );

    if (!confirmed) return;

    try {
        const response = await authenticatedFetch(
            `${API_URL}/auth/delete-account/${encodeURIComponent(STUDENT_ID)}`,
            {
                method: "DELETE",
                headers: {Authorization: "Bearer " + (sessionStorage.getItem("access_token") || "")}
            }
        );

        let data = {};

        try {
            data = await response.json();
        } catch (_) {
            // The server may return an empty response.
        }

        if (!response.ok) {
            throw new Error(
                data.detail || "Unable to delete account."
            );
        }

        sessionStorage.removeItem("student_id");
        sessionStorage.removeItem("student_profile");
        sessionStorage.removeItem("student_name");
        sessionStorage.removeItem("token");
        sessionStorage.removeItem("access_token");

        alert("Your account has been deleted successfully.");
        window.location.href = "login.html";

    } catch (error) {
        console.error("Account deletion error:", error);

        alert(error.message || "Unable to delete account.");
    }
}

// ==========================================
// INITIALIZE
// ==========================================

document.addEventListener("DOMContentLoaded", function () {
    loadStudentProfile();
});