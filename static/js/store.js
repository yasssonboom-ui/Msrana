(() => {
  const cartKey = "ms-rana-shopping-bag";
  const productCards = [...document.querySelectorAll(".product-card")];
  const productData = new Map((window.MsRanaProducts || []).map((product) => [Number(product.id), product]));
  const drawer = document.querySelector(".cart-drawer");
  const checkoutForm = document.querySelector("[data-checkout-form]");
  const cartLines = document.querySelector("[data-cart-lines]");
  let cart = readCart();

  function readCart() {
    try {
      const saved = JSON.parse(localStorage.getItem(cartKey) || "[]");
      if (!Array.isArray(saved)) return [];
      return saved.flatMap((line) => {
        const id = Number(line.id);
        const quantity = Math.min(50, Math.floor(Number(line.quantity)));
        const product = productData.get(id);
        if (!product || quantity < 1) return [];
        const savedOptions = line.options && typeof line.options === "object" && !Array.isArray(line.options)
          ? line.options
          : {};
        const options = Object.fromEntries(
          Object.entries(product.options || {}).map(([name, values]) => [
            name,
            values.includes(savedOptions[name]) ? savedOptions[name] : "",
          ]),
        );
        return [{ id, quantity, options }];
      });
    } catch (error) {
      console.warn("مقدرناش نقرأ الشنطة المحفوظة.", error);
      return [];
    }
  }

  function saveCart() {
    localStorage.setItem(cartKey, JSON.stringify(cart));
    renderCart();
  }

  function openCart() {
    document.body.classList.add("cart-open");
    drawer?.setAttribute("aria-hidden", "false");
    document.querySelector(".cart-drawer input")?.focus({ preventScroll: true });
  }

  function closeCart() {
    document.body.classList.remove("cart-open");
    drawer?.setAttribute("aria-hidden", "true");
  }

  function renderCart() {
    const itemCount = cart.reduce((total, line) => total + line.quantity, 0);
    document.querySelectorAll("[data-cart-count]").forEach((counter) => {
      counter.textContent = itemCount.toLocaleString("ar-EG");
    });

    if (!cartLines) return;
    if (!cart.length) {
      cartLines.innerHTML = '<div class="cart-empty">شنطتك مستنية حاجة حلوة.</div>';
    } else {
      cartLines.innerHTML = cart.map((line) => {
        const product = productData.get(line.id);
        const optionControls = Object.entries(product.options || {}).map(([name, values]) => `
          <label class="cart-option-label">${escapeHtml(name)}
            <select data-line-option="${cart.indexOf(line)}" data-option-name="${escapeHtml(name)}" required>
              <option value="">اختاري ${escapeHtml(name)}</option>
              ${values.map((value) => `<option value="${escapeHtml(value)}" ${line.options[name] === value ? "selected" : ""}>${escapeHtml(value)}</option>`).join("")}
            </select>
          </label>
        `).join("");
        return `<div class="cart-line">
          <div class="cart-line-art">رنا</div>
          <div class="cart-line-copy">
            <strong>${escapeHtml(product.name)}</strong>
            <small>${formatPrice(product.price)} جنيه للقطعة</small>
            ${optionControls}
            <div class="cart-line-controls">
              <button type="button" data-line-quantity="${cart.indexOf(line)}" data-change="-1" aria-label="شيلي واحدة من ${escapeHtml(product.name)}">−</button>
              <span>${line.quantity.toLocaleString("ar-EG")}</span>
              <button type="button" data-line-quantity="${cart.indexOf(line)}" data-change="1" aria-label="ضيفي واحدة من ${escapeHtml(product.name)}">+</button>
            </div>
          </div>
          <strong class="cart-line-price">${formatPrice(product.price * line.quantity)} جنيه</strong>
        </div>`;
      }).join("");
    }

    const subtotal = cart.reduce((total, line) => {
      return total + productData.get(line.id).price * line.quantity;
    }, 0);
    document.querySelectorAll("[data-cart-total]").forEach((element) => {
      element.textContent = `${formatPrice(subtotal)} جنيه`;
    });
    if (checkoutForm) {
      checkoutForm.querySelector("button").disabled = cart.length === 0 || !cart.every(hasCompleteOptions);
    }
  }

  function hasCompleteOptions(line) {
    const options = productData.get(line.id)?.options || {};
    return Object.entries(options).every(([name, values]) => values.includes(line.options[name]));
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[character]);
  }

  function formatPrice(value) {
    return new Intl.NumberFormat("ar-EG", { maximumFractionDigits: 2 }).format(value);
  }

  document.querySelectorAll("[data-open-cart]").forEach((button) => {
    button.addEventListener("click", openCart);
  });
  document.querySelectorAll("[data-close-cart]").forEach((element) => {
    element.addEventListener("click", closeCart);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeCart();
  });

  function addProduct(button, form = null) {
    if (form && !form.reportValidity()) return;
    const id = Number(button.dataset.addProduct);
    const product = productData.get(id);
    if (!product) return;
    const options = {};
    if (form) {
      form.querySelectorAll("[data-option-name]").forEach((select) => {
        options[select.dataset.optionName] = select.value;
      });
    }
    const quantity = form ? Math.min(50, Math.max(1, Number(form.elements.quantity.value) || 1)) : 1;
    const line = cart.find((item) => item.id === id && JSON.stringify(item.options) === JSON.stringify(options));
    if (line) line.quantity = Math.min(50, line.quantity + quantity);
    else cart.push({ id, quantity, options });
    saveCart();
    openCart();
  }

  document.querySelectorAll("[data-add-product]").forEach((button) => {
    if (button.closest("[data-variation-form]")) return;
    button.addEventListener("click", () => addProduct(button));
  });
  document.querySelectorAll("[data-variation-form]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      addProduct(form.querySelector("[data-add-product]"), form);
    });
  });

  cartLines?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-line-quantity]");
    if (!button) return;
    const line = cart[Number(button.dataset.lineQuantity)];
    if (!line) return;
    line.quantity += Number(button.dataset.change);
    cart = cart.filter((item) => item.quantity > 0);
    saveCart();
  });

  cartLines?.addEventListener("change", (event) => {
    const select = event.target.closest("[data-line-option]");
    if (!select) return;
    const line = cart[Number(select.dataset.lineOption)];
    if (!line) return;
    line.options[select.dataset.optionName] = select.value;
    saveCart();
  });

  document.querySelectorAll("[data-description-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const description = button.closest(".product-copy").querySelector(".product-description");
      const expanded = description.classList.toggle("is-expanded");
      button.setAttribute("aria-expanded", String(expanded));
      button.textContent = expanded ? "اقري أقل" : "اقري أكتر";
    });
  });

  const optionRows = document.querySelector("[data-option-rows]");
  const addOptionButton = document.querySelector("[data-add-option]");
  addOptionButton?.addEventListener("click", () => {
    if (!optionRows || optionRows.children.length >= 8) return;
    const row = document.createElement("div");
    row.className = "option-row";
    row.innerHTML = `
      <input name="option_name" maxlength="40" aria-label="اسم التفصيلة" placeholder="مثال: اللون">
      <input name="option_values" maxlength="500" aria-label="اختيارات التفصيلة" placeholder="وردي، أبيض">
      <button class="remove-option-row" type="button" aria-label="امسحي التفصيلة">×</button>
    `;
    optionRows.append(row);
    if (optionRows.children.length >= 8) addOptionButton.disabled = true;
  });
  optionRows?.addEventListener("click", (event) => {
    const removeButton = event.target.closest(".remove-option-row");
    if (!removeButton) return;
    removeButton.closest(".option-row").remove();
    addOptionButton.disabled = false;
  });

  document.querySelectorAll("[data-filter]").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll("[data-filter]").forEach((filter) => filter.classList.remove("is-active"));
      button.classList.add("is-active");
      const category = button.dataset.filter;
      productCards.forEach((card) => {
        card.hidden = category !== "all" && card.dataset.category !== category;
      });
    });
  });

  if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    document.querySelectorAll("[data-product-gallery]").forEach((gallery) => {
      const photos = [...gallery.querySelectorAll(".product-photo")];
      if (photos.length < 2) return;

      let activeIndex = photos.findIndex((photo) => photo.classList.contains("is-active"));
      window.setInterval(() => {
        photos[activeIndex].classList.remove("is-active");
        activeIndex = (activeIndex + 1) % photos.length;
        photos[activeIndex].classList.add("is-active");
      }, 3200);
    });
  }

  checkoutForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const message = document.querySelector("[data-checkout-message]");
    const button = checkoutForm.querySelector("button");
    message.textContent = "";
    button.disabled = true;

    try {
      const formData = new FormData(checkoutForm);
      const response = await fetch("/checkout", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": document.querySelector('meta[name="csrf-token"]').content,
        },
        body: JSON.stringify({
          customer: {
            name: formData.get("name"),
            email: formData.get("email"),
            phone: formData.get("phone"),
            address: formData.get("address"),
          },
          items: cart,
        }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "مقدرناش نسجل طلبك، جربي تاني.");
      cart = [];
      saveCart();
      checkoutForm.reset();
      message.classList.add("success-message");
      message.textContent = "شكراً يا قمر، طلبك وصلنا وهنكلمك قريب.";
      window.setTimeout(() => {
        message.textContent = "";
        message.classList.remove("success-message");
        closeCart();
      }, 2800);
    } catch (error) {
      message.classList.remove("success-message");
      message.textContent = error.message || "حصلت مشكلة، جربي تاني من فضلك.";
    } finally {
      button.disabled = cart.length === 0;
    }
  });

  if (window.gsap) {
    if (document.querySelector(".hero")) {
      const intro = gsap.timeline({ defaults: { ease: "power2.out" } });
      intro.from(".hero-copy > *", { y: 22, autoAlpha: 0, duration: 0.7, stagger: 0.12 });
      intro.from(".perfume", { y: 180, rotate: -8, duration: 1.15, ease: "back.out(1.35)" }, "-=0.55");
      intro.from(".art-orbit", { scale: 0.82, autoAlpha: 0, duration: 0.85, stagger: 0.12 }, "-=0.8");
      gsap.from(".product-card", {
        y: 28,
        autoAlpha: 0,
        duration: 0.65,
        stagger: 0.14,
        delay: 0.45,
        ease: "power2.out",
      });
    }
    if (document.querySelector(".dashboard-page")) {
      gsap.from(".metric-card, .dashboard-panel", {
        y: 18,
        autoAlpha: 0,
        duration: 0.55,
        stagger: 0.1,
        delay: 0.1,
        ease: "power2.out",
      });
    }
  }

  renderCart();
})();
