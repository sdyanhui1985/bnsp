(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const phone = $("phoneLabel");
  const logout = $("logout");

  fetch("/auth/me")
    .then((response) => response.json())
    .then((user) => {
      if (!user.phone) {
        location.replace("/login");
        return;
      }
      if (phone) phone.textContent = user.phone;
    })
    .catch(() => {});

  if (logout) {
    logout.addEventListener("click", async () => {
      logout.disabled = true;
      try {
        const response = await fetch("/auth/logout", { method: "POST" });
        if (!response.ok) throw new Error();
        localStorage.removeItem("bnsp.activeRoleId");
        localStorage.removeItem("bnsp.activeJobId");
        location.replace("/login");
      } catch (error) {
        logout.disabled = false;
        phone.textContent = "退出失败，请重试";
      }
    });
  }
})();
