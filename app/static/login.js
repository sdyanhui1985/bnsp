(() => {
  const phone = document.getElementById("phone");
  const code = document.getElementById("code");
  const notice = document.getElementById("notice");
  const send = document.getElementById("sendCode");
  const submit = document.getElementById("signIn");
  let testCode = "";
  let sending = false;
  let retryAt = 0;

  function message(text, error = false) {
    notice.textContent = text;
    notice.classList.toggle("error", error);
  }

  function validPhone() {
    if (/^1[3-9][0-9]{9}$/.test(phone.value)) return true;
    message("请输入 11 位中国大陆手机号", true);
    phone.focus();
    return false;
  }

  async function post(path, data) {
    const response = await fetch("/auth/" + path, {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify(data)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "请检查输入后重试");
    return result;
  }

  function countdown() {
    const seconds = Math.ceil((retryAt - Date.now()) / 1000);
    send.disabled = seconds > 0;
    send.textContent = seconds > 0 ? seconds + " 秒后重发" : "获取验证码";
    if (seconds > 0) setTimeout(countdown, 1000);
  }

  phone.oninput = () => {
    phone.value = phone.value.replace(/[^0-9]/g, "");
    code.value = "";
    testCode = "";
    message("");
  };
  code.oninput = () => {
    code.value = code.value.replace(/[^0-9]/g, "");
    message(testCode);
  };
  send.onclick = async () => {
    if (!validPhone() || sending) return;
    sending = send.disabled = phone.readOnly = true;
    send.textContent = "发送中…";
    try {
      const result = await post("code", {phone:phone.value});
      retryAt = Date.now() + 60000;
      testCode = result.test_code ? "本机测试码：" + result.test_code + "（5 分钟内有效）" : "";
      message(testCode || "验证码已发送，5 分钟内有效");
      code.focus();
    } catch (err) {
      message(err instanceof TypeError ? "网络异常，请稍后重试" : err.message, true);
    } finally {
      sending = phone.readOnly = false;
      countdown();
    }
  };

  document.getElementById("loginForm").onsubmit = async event => {
    event.preventDefault();
    if (sending || !validPhone() || submit.disabled) return;
    if (!/^[0-9]{6}$/.test(code.value)) {
      message("请输入 6 位验证码", true);
      code.focus();
      return;
    }
    submit.disabled = true;
    try {
      await post("login", {phone:phone.value, code:code.value});
    location.replace("/themes");
    } catch (err) {
      message(err instanceof TypeError ? "网络异常，请稍后重试" : err.message, true);
      code.select();
      submit.disabled = false;
    }
  };
  fetch("/auth/me").then(response => response.json()).then(user => {
    if (user.phone) location.replace("/themes");
    else if (user.local && !notice.textContent) message("本机测试模式，验证码将在此显示，不发送短信。");
    else if (!user.local && !notice.textContent) message("请先点击“获取验证码”，再输入 6 位验证码。");
  }).catch(() => message("登录服务暂不可用", true));
})();
