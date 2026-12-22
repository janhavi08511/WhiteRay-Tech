(() => {
  const nav = document.querySelector('.main-nav');
  const navToggle = document.querySelector('[data-nav-toggle]');
  const siteHeader = document.querySelector('[data-site-header]');

  if (document.body.dataset.homePage === 'true') {
    document.querySelectorAll('[data-home-section]').forEach((link) => {
      const target = document.getElementById(link.dataset.homeSection);
      if (target) link.setAttribute('href', `#${target.id}`);
    });
  }

  const closeNav = () => {
    nav?.classList.remove('is-open');
    navToggle?.setAttribute('aria-expanded', 'false');
    document.querySelectorAll('[data-submenu-toggle]').forEach((button) => {
      button.setAttribute('aria-expanded', 'false');
      button.closest('.nav-group')?.classList.remove('is-open');
    });
  };

  navToggle?.addEventListener('click', () => {
    const expanded = navToggle.getAttribute('aria-expanded') === 'true';
    navToggle.setAttribute('aria-expanded', String(!expanded));
    nav?.classList.toggle('is-open', !expanded);
  });

  document.querySelectorAll('[data-submenu-toggle]').forEach((button) => {
    button.addEventListener('click', () => {
      const group = button.closest('.nav-group');
      const expanded = button.getAttribute('aria-expanded') === 'true';
      button.setAttribute('aria-expanded', String(!expanded));
      group?.classList.toggle('is-open', !expanded);
    });
  });

  nav?.querySelectorAll('a').forEach((link) => {
    link.addEventListener('click', () => {
      if (window.matchMedia('(max-width: 860px)').matches) closeNav();
    });
  });

  document.querySelectorAll('[data-relationship-logo]').forEach((image) => {
    const showFallback = () => {
      image.hidden = true;
      const fallback = image.nextElementSibling;
      if (fallback) fallback.hidden = false;
    };
    image.addEventListener('error', showFallback, { once: true });
    if (image.complete && image.naturalWidth === 0) showFallback();
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeNav();
  });

  window.addEventListener('resize', () => {
    if (window.innerWidth > 860) closeNav();
  });

  const updateHeader = () => {
    siteHeader?.classList.toggle('is-scrolled', window.scrollY > 8);
  };
  updateHeader();
  window.addEventListener('scroll', updateHeader, { passive: true });

  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const animationEnabled = document.documentElement.dataset.animations !== 'false';
  document.querySelectorAll('[data-home-carousel], [data-component-carousel]').forEach((carousel) => {
    const slides = [...carousel.querySelectorAll('[data-carousel-slide]')];
    if (slides.length < 2) return;

    const dotContainer = carousel.querySelector('[data-carousel-dots]');
    if (dotContainer && !dotContainer.children.length) {
      slides.forEach((slide, index) => {
        const dot = document.createElement('button');
        dot.type = 'button';
        dot.dataset.carouselGo = String(index);
        dot.setAttribute('aria-label', `Show image ${index + 1}`);
        dot.setAttribute('aria-pressed', String(index === 0));
        dotContainer.append(dot);
      });
    }
    const dots = [...carousel.querySelectorAll('[data-carousel-go]')];
    const pauseButton = carousel.querySelector('[data-carousel-pause]');
    const autoplay = carousel.dataset.carouselAutoplay !== 'false';
    const minimumInterval = carousel.matches('[data-home-carousel]') ? 1000 : 2000;
    const defaultInterval = carousel.matches('[data-home-carousel]') ? 1500 : 6000;
    const interval = Math.max(minimumInterval, Math.min(15000, Number(carousel.dataset.carouselInterval) || defaultInterval));
    const transition = Math.max(100, Math.min(2000, Number(carousel.dataset.carouselTransition) || 500));
    const reverse = carousel.dataset.carouselDirection === 'right';
    let activeIndex = 0;
    let timer;
    let paused = reduceMotion || !animationEnabled || !autoplay;
    let interacting = false;

    const showSlide = (nextIndex) => {
      activeIndex = (nextIndex + slides.length) % slides.length;
      slides.forEach((slide, index) => {
        const active = index === activeIndex;
        slide.classList.toggle('is-active', active);
        slide.setAttribute('aria-hidden', String(!active));
        slide.inert = !active;
      });
      dots.forEach((dot, index) => {
        dot.setAttribute('aria-pressed', String(index === activeIndex));
      });
    };

    const stop = () => {
      window.clearInterval(timer);
      timer = undefined;
    };
    const start = () => {
      stop();
      if (!paused && !interacting && !document.hidden) {
        timer = window.setInterval(() => showSlide(activeIndex + (reverse ? -1 : 1)), interval);
      }
    };

    carousel.style.setProperty('--carousel-transition', `${transition}ms`);
    carousel.querySelector('[data-carousel-previous], [data-carousel-prev]')?.addEventListener('click', () => {
      showSlide(activeIndex - 1);
      start();
    });
    carousel.querySelector('[data-carousel-next]')?.addEventListener('click', () => {
      showSlide(activeIndex + 1);
      start();
    });
    dots.forEach((dot) => dot.addEventListener('click', () => {
      showSlide(Number(dot.dataset.carouselGo));
      start();
    }));
    pauseButton?.addEventListener('click', () => {
      paused = !paused;
      pauseButton.textContent = paused ? 'Play slideshow' : 'Pause slideshow';
      start();
    });
    if (!carousel.matches('[data-home-carousel]')) {
      carousel.addEventListener('mouseenter', () => { interacting = true; stop(); });
      carousel.addEventListener('mouseleave', () => { interacting = false; start(); });
      carousel.addEventListener('focusin', () => { interacting = true; stop(); });
      carousel.addEventListener('focusout', (event) => {
        if (!carousel.contains(event.relatedTarget)) {
          interacting = false;
          start();
        }
      });
    }
    document.addEventListener('visibilitychange', start);

    let touchStartX = 0;
    let touchStartY = 0;
    carousel.addEventListener('touchstart', (event) => {
      if (!event.changedTouches.length) return;
      touchStartX = event.changedTouches[0].clientX;
      touchStartY = event.changedTouches[0].clientY;
    }, { passive: true });
    carousel.addEventListener('touchend', (event) => {
      if (!event.changedTouches.length) return;
      const deltaX = event.changedTouches[0].clientX - touchStartX;
      const deltaY = event.changedTouches[0].clientY - touchStartY;
      if (Math.abs(deltaX) < 45 || Math.abs(deltaX) < Math.abs(deltaY) * 1.25) return;
      showSlide(deltaX < 0 ? activeIndex + 1 : activeIndex - 1);
      start();
    }, { passive: true });

    if (pauseButton) pauseButton.textContent = paused ? 'Play slideshow' : 'Pause slideshow';
    showSlide(0);
    start();
  });

  const interactionCardSelector = [
    '.card',
    '.stat-card',
    '.home-carousel-stat',
    '.slide-card',
    '.service-feature-card',
    '.product-showcase-card',
    '.team-member-card',
    '.about-partner-card',
    '.about-metric-card',
    '.about-highlight-card',
    '.about-detail-card',
    '.testimonial-card',
    '.relationship-card',
    '.contact-info-card',
    '.contact-form-card',
    '.service-benefit-card',
    '.process-showcase__card',
    '.process-card',
    '.timeline-card',
    '.component-card',
  ].join(', ');
  document.querySelectorAll(interactionCardSelector).forEach((card) => {
    card.dataset.cardInteraction = 'true';
    if (card.matches('.service-feature-card, .product-showcase-card')) return;
    if (card.firstElementChild?.classList.contains('card-interaction-sweep')) return;
    const sweep = document.createElement('span');
    sweep.className = 'card-interaction-sweep';
    sweep.setAttribute('aria-hidden', 'true');
    card.prepend(sweep);
  });

  if ('IntersectionObserver' in window && !reduceMotion && animationEnabled) {
    const revealCardSelector = [
      '.card',
      '.stat-card',
      '.slide-card',
      '.service-feature-card',
      '.product-showcase-card',
      '.team-member-card',
      '.about-partner-card',
      '.about-metric-card',
      '.about-highlight-card',
      '.about-detail-card',
      '.testimonial-card',
      '.relationship-card',
      '.contact-info-card',
      '.contact-form-card',
      '.service-benefit-card',
      '.process-showcase__card',
      '.process-card',
      '.timeline-card',
      '.component-card',
    ].join(', ');
    const revealSelector = [
      revealCardSelector,
      '.section-heading',
      '.hero-visual',
      '.contact-page-hero__content',
      '.team-section__heading',
      '.relationship-section__heading',
      '.services-page-hero__content',
      '.products-page-hero__content',
      '.showcase-cta__panel',
      '.about-overview__grid',
      '.home-intro',
    ].join(', ');
    const revealTargets = new Set([...document.querySelectorAll(revealSelector)]
      .filter((element) => !element.closest('.dynamic-section')));
    document.querySelectorAll('[data-animate]').forEach((section) => {
      section.dataset.reveal = '';
      const duration = Number(section.dataset.animationDuration) || 450;
      const baseDelay = Number(section.dataset.animationDelay) || 0;
      const stagger = Number(section.dataset.stagger) || 0;
      section.style.setProperty('--animation-duration', `${duration}ms`);
      section.style.setProperty('--animation-delay', `${baseDelay}ms`);
      const children = [...section.querySelectorAll('[data-component-card]')];
      children.forEach((child, index) => {
        child.dataset.reveal = '';
        child.dataset.animate = section.dataset.animate;
        child.style.setProperty('--animation-duration', `${duration}ms`);
        const delay = baseDelay + index * stagger;
        child.style.setProperty('--animation-delay', `${delay}ms`);
        revealTargets.add(child);
      });
      revealTargets.add(section);
    });
    const targets = [...revealTargets];
    targets.forEach((element) => {
      element.dataset.reveal = '';
      if (element.style.getPropertyValue('--animation-delay')) return;
      const isCardTarget = element.matches(revealCardSelector);
      const siblingSelector = isCardTarget ? revealCardSelector : revealSelector;
      const siblings = [...(element.parentElement?.children || [])]
        .filter((sibling) => sibling.matches(siblingSelector));
      const index = siblings.indexOf(element);
      if (index > 0 || isCardTarget) {
        const delay = isCardTarget
          ? (index + 1) * 100
          : Math.min(index * 80, 400);
        element.style.setProperty('--animation-delay', `${delay}ms`);
      }
    });
    document.documentElement.classList.add('motion-ready');
    const observer = new IntersectionObserver((entries, currentObserver) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          currentObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -24px 0px' });
    targets.forEach((element) => observer.observe(element));
  }
})();
