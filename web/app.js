(() => {
  "use strict";

  const FALLBACK_CITIES = [
    { value: "上海市", label: "上海" },
    { value: "北京市", label: "北京" },
    { value: "广州市", label: "广州" },
    { value: "深圳市", label: "深圳" },
    { value: "杭州市", label: "杭州" },
    { value: "成都市", label: "成都" },
  ];

  const FALLBACK_DATE_VALUES = ["今天", "明天", "后天", "大后天"];
  const WEEKDAYS = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];

  const ADVICE_ITEMS = [
    { key: "top", label: "上装", icon: "👕" },
    { key: "bottom", label: "下装", icon: "👖" },
    { key: "shoes", label: "鞋子", icon: "👟" },
    { key: "accessories", label: "配饰", icon: "🧣" },
  ];

  const STAGE_LABELS = {
    input: "输入校验",
    weather: "天气查询",
    ai: "AI 建议生成",
    server: "服务处理",
  };

  const els = {
    form: document.getElementById("advice-form"),
    citySelect: document.getElementById("city-select"),
    dateOptions: document.getElementById("date-options"),
    submitBtn: document.getElementById("submit-btn"),
    resultPanel: document.getElementById("result-panel"),
  };

  const state = {
    city: null,
    date: "明天",
    loading: false,
  };

  function element(tagName, className, text) {
    const node = document.createElement(tagName);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function decodeIsoDate(isoDate) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(isoDate || ""));
    if (!match) {
      return null;
    }

    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const parsed = new Date(Date.UTC(year, month - 1, day));
    if (
      parsed.getUTCFullYear() !== year
      || parsed.getUTCMonth() !== month - 1
      || parsed.getUTCDate() !== day
    ) {
      return null;
    }

    return {
      year,
      month,
      day,
      weekday: WEEKDAYS[parsed.getUTCDay()],
    };
  }

  function monthDayText(isoDate) {
    const parts = decodeIsoDate(isoDate);
    return parts ? `${parts.month}月${parts.day}日` : "";
  }

  function fullDateText(isoDate) {
    const parts = decodeIsoDate(isoDate);
    return parts ? `${parts.month}月${parts.day}日 · ${parts.weekday}` : String(isoDate || "");
  }

  function fallbackDateOptions() {
    const now = new Date();
    const base = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    return FALLBACK_DATE_VALUES.map((value, index) => {
      const current = new Date(
        base.getFullYear(),
        base.getMonth(),
        base.getDate() + index,
      );
      const isoDate = [
        current.getFullYear(),
        String(current.getMonth() + 1).padStart(2, "0"),
        String(current.getDate()).padStart(2, "0"),
      ].join("-");
      return {
        value,
        label: value,
        date: isoDate,
        weekday: WEEKDAYS[current.getDay()],
      };
    });
  }

  function normalizedOptions(payload) {
    const rawCities = payload && Array.isArray(payload.cities) ? payload.cities : [];
    const rawDates = payload && Array.isArray(payload.dates) ? payload.dates : [];

    const cities = rawCities
      .filter((city) => city && typeof city.value === "string" && typeof city.label === "string")
      .map((city) => ({ value: city.value, label: city.label }));
    const dates = rawDates
      .filter((item) => item && typeof item.value === "string" && typeof item.date === "string")
      .map((item) => ({
        value: item.value,
        label: typeof item.label === "string" ? item.label : item.value,
        date: item.date,
        weekday: typeof item.weekday === "string" ? item.weekday : "",
      }));

    return {
      cities: cities.length ? cities : FALLBACK_CITIES,
      dates: dates.length ? dates : fallbackDateOptions(),
    };
  }

  function updateDatePressed() {
    els.dateOptions.querySelectorAll("button[data-date]").forEach((button) => {
      button.setAttribute(
        "aria-pressed",
        button.dataset.date === state.date ? "true" : "false",
      );
    });
  }

  function renderCities(cities) {
    const fragment = document.createDocumentFragment();
    cities.forEach((city) => {
      const option = document.createElement("option");
      option.value = city.value;
      option.textContent = city.label;
      fragment.appendChild(option);
    });
    els.citySelect.replaceChildren(fragment);

    const preferred = state.city;
    const selected = cities.some((city) => city.value === preferred)
      ? preferred
      : (cities.find((city) => city.value === "上海市") || cities[0]).value;
    els.citySelect.value = selected;
    state.city = selected;
  }

  function renderDates(dates) {
    const fragment = document.createDocumentFragment();
    dates.forEach((item) => {
      const button = element("button", "date-option");
      button.type = "button";
      button.dataset.date = item.value;

      const dateText = monthDayText(item.date);
      button.appendChild(element("span", "date-name", item.label));
      if (dateText) {
        button.appendChild(element("span", "date-sub", dateText));
      }

      const accessibleDate = [dateText, item.weekday].filter(Boolean).join(" ");
      button.setAttribute(
        "aria-label",
        accessibleDate ? `${item.label}，${accessibleDate}` : item.label,
      );
      if (accessibleDate) {
        button.title = accessibleDate;
      }
      button.setAttribute("aria-pressed", "false");
      fragment.appendChild(button);
    });
    els.dateOptions.replaceChildren(fragment);

    const preferred = state.date;
    state.date = dates.some((item) => item.value === preferred)
      ? preferred
      : (dates.find((item) => item.value === "明天") || dates[0]).value;
    updateDatePressed();
  }

  function applyOptions(options) {
    renderCities(options.cities);
    renderDates(options.dates);
  }

  async function loadServerOptions() {
    try {
      const response = await fetch("/api/options", {
        headers: { Accept: "application/json" },
        cache: "no-store",
      });
      if (!response.ok) {
        return;
      }
      const payload = await response.json();
      if (!state.loading) {
        applyOptions(normalizedOptions(payload));
      }
    } catch (error) {
      // 页面已经有一份本地选项，选项刷新失败时仍可正常使用。
    }
  }

  function renderLoading() {
    const wrapper = element("div", "loading-state");
    const copy = element("div", "loading-copy");
    const sun = element("div", "loading-sun");
    sun.setAttribute("aria-hidden", "true");

    const text = element("div");
    text.append(
      element("h3", null, "正在看看天气，挑选合适的穿搭…"),
      element("p", null, "马上就好，稍等一下下哦"),
    );
    copy.append(sun, text);

    const skeletonGrid = element("div", "skeleton-grid");
    skeletonGrid.setAttribute("aria-hidden", "true");
    for (let index = 0; index < 4; index += 1) {
      skeletonGrid.appendChild(element("div", "skeleton-card"));
    }

    wrapper.append(copy, skeletonGrid);
    els.resultPanel.replaceChildren(wrapper);
  }

  function setLoading(loading) {
    state.loading = loading;
    els.submitBtn.disabled = loading;
    els.submitBtn.classList.toggle("is-loading", loading);
    els.citySelect.disabled = loading;
    els.dateOptions.querySelectorAll("button").forEach((button) => {
      button.disabled = loading;
    });

    const label = els.submitBtn.querySelector(".btn-label");
    if (label) {
      label.textContent = loading ? "正在为你搭配…" : "看看怎么穿";
    }

    els.form.setAttribute("aria-busy", loading ? "true" : "false");
    if (loading) {
      els.resultPanel.setAttribute("aria-busy", "true");
      renderLoading();
    } else {
      els.resultPanel.setAttribute("aria-busy", "false");
    }
  }

  function cleanErrorMessage(message) {
    const cleaned = String(message || "")
      .replace(/^\s*❌\s*/u, "")
      .replace(/^\[(?:input|weather|ai|server)\]\s*/i, "")
      .trim();
    return cleaned || "请稍后再试一次吧。";
  }

  function renderError(message, options = {}) {
    const box = element("div", "message-state");
    box.setAttribute("role", "alert");

    const icon = element("div", "message-icon", options.icon || "🌦️");
    icon.setAttribute("aria-hidden", "true");
    const body = element("div", "message-body");
    body.append(
      element("h3", null, options.title || "这次没能拿到穿搭建议"),
      element("p", null, cleanErrorMessage(message)),
    );

    const stageLabel = STAGE_LABELS[options.stage];
    if (stageLabel && !options.hideStage) {
      body.appendChild(element("span", "message-meta", `出错环节：${stageLabel}`));
    }

    box.append(icon, body);
    els.resultPanel.replaceChildren(box);
  }

  function temperatureItem(label, rawValue, variant) {
    const item = element("div", `temp-item temp-item--${variant}`);
    item.appendChild(element("span", "temp-label", label));

    const numeric = Number(rawValue);
    const hasValue = rawValue !== null && rawValue !== undefined && rawValue !== ""
      && Number.isFinite(numeric);
    const value = element("strong", "temp-value", hasValue ? String(numeric) : "--");
    if (hasValue) {
      value.appendChild(element("span", "temp-unit", "℃"));
    }
    item.appendChild(value);
    return item;
  }

  function weatherChip(icon, label, value) {
    const chip = element("div", "weather-chip");
    const iconNode = element("span", "weather-chip-icon", icon);
    iconNode.setAttribute("aria-hidden", "true");
    const copy = element("div");
    copy.append(
      element("small", null, label),
      element("strong", null, value || "暂无"),
    );
    chip.append(iconNode, copy);
    return chip;
  }

  function renderAdvice(result) {
    const weather = result.weather && typeof result.weather === "object"
      ? result.weather
      : {};
    const advice = result.advice && typeof result.advice === "object"
      ? result.advice
      : {};
    const city = result.city || state.city || "";
    const dateText = fullDateText(result.date || weather.date);

    const stack = element("div", "result-stack");

    const weatherCard = element("div", "weather-card");
    weatherCard.setAttribute("aria-label", `${city}${dateText}天气概况`);
    const weatherCopy = element("div", "weather-copy");
    const place = element("p", "weather-place");
    const pin = element("span", null, "📍");
    pin.setAttribute("aria-hidden", "true");
    place.append(pin, city);
    if (dateText) {
      place.appendChild(element("span", "weather-date", `· ${dateText}`));
    }

    const temperatures = element("div", "weather-temps");
    const divider = element("span", "temp-divider");
    divider.setAttribute("aria-hidden", "true");
    temperatures.append(
      temperatureItem("白天最高", weather.day_temp, "day"),
      divider,
      temperatureItem("夜间最低", weather.night_temp, "night"),
    );
    weatherCopy.append(place, temperatures);

    const details = element("div", "weather-details");
    details.append(
      weatherChip("🌤️", "天气", weather.weather),
      weatherChip("🍃", "风向风力", weather.wind),
    );
    weatherCard.append(weatherCopy, details);

    const heading = element("div", "advice-heading");
    heading.append(
      element("h2", null, "这份穿搭清单"),
      element("p", null, "从上到下，都替你想到啦"),
    );

    const grid = element("div", "advice-grid");
    ADVICE_ITEMS.forEach((item) => {
      const adviceItem = advice[item.key];
      if (!adviceItem || typeof adviceItem !== "object") {
        return;
      }

      const card = element("article", "advice-card");
      const icon = element("div", "advice-icon", item.icon);
      icon.setAttribute("aria-hidden", "true");
      const content = element("div", "advice-content");
      const recommendation = String(adviceItem.recommendation || "暂无建议");
      const reason = String(adviceItem.reason || "").trim();

      content.append(
        element("p", "advice-category", item.label),
        element("h3", "advice-recommendation", recommendation),
      );
      if (reason) {
        content.appendChild(element("p", "advice-reason", reason));
      }
      card.append(icon, content);
      grid.appendChild(card);
    });

    stack.append(weatherCard, heading, grid);
    els.resultPanel.replaceChildren(stack);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (state.loading) {
      return;
    }

    const city = els.citySelect.value || state.city;
    const date = state.date;
    if (!city || !date) {
      renderError("先选好城市和日期，再点按钮试试看吧。", {
        title: "还差一点点信息",
        icon: "🧭",
      });
      return;
    }

    state.city = city;
    setLoading(true);

    try {
      const response = await fetch("/api/advice", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({ city, date }),
      });

      let payload = null;
      try {
        payload = await response.json();
      } catch (error) {
        payload = null;
      }

      if (!response.ok) {
        const apiMessage = payload && typeof payload.error === "string"
          ? payload.error
          : `服务暂时没有响应好（状态码 ${response.status}），请稍后再试一次。`;
        renderError(apiMessage, {
          stage: payload && payload.stage,
          title: "查询暂时没有成功",
        });
        return;
      }

      if (!payload || typeof payload !== "object") {
        renderError("服务返回的内容不太对，请稍后再试一下。", {
          title: "返回内容走丢了",
        });
        return;
      }

      if (!payload.ok) {
        renderError(payload.error || "这次没有拿到穿搭建议，换个日期再试试看吧。", {
          stage: payload.stage,
        });
        return;
      }

      renderAdvice(payload);
    } catch (error) {
      if (window.location.protocol === "file:") {
        renderError("请先启动本地服务，再打开终端里显示的网址，就能查询天气和穿搭啦。", {
          title: "页面还没有连上服务",
          icon: "🔌",
          hideStage: true,
        });
      } else {
        renderError("暂时连接不上服务，请确认本地服务还在运行，然后再试一次哦。", {
          title: "小助手暂时不在线",
          icon: "🛰️",
        });
      }
    } finally {
      setLoading(false);
    }
  }

  function wireEvents() {
    els.dateOptions.addEventListener("click", (event) => {
      if (state.loading || !(event.target instanceof Element)) {
        return;
      }
      const button = event.target.closest("button[data-date]");
      if (!button || button.disabled) {
        return;
      }
      state.date = button.dataset.date;
      updateDatePressed();
    });

    els.citySelect.addEventListener("change", () => {
      state.city = els.citySelect.value;
    });

    els.form.addEventListener("submit", handleSubmit);
  }

  function init() {
    wireEvents();
    applyOptions({ cities: FALLBACK_CITIES, dates: fallbackDateOptions() });

    if (window.location.protocol === "file:") {
      renderError("请先启动本地服务，再打开终端里显示的网址，就能查询天气和穿搭啦。", {
        title: "页面还没有连上服务",
        icon: "🔌",
        hideStage: true,
      });
      return;
    }

    loadServerOptions();
  }

  init();
})();
