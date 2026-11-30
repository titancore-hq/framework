(() => {
  let rendererStarted = false;

  const syncHero = () => {
    const mountedHero = document.querySelector("body > #hero");
    const incomingHero = document.querySelector(".ts-home #hero");

    if (mountedHero) {
      incomingHero?.remove();
      return;
    }

    if (!incomingHero) return;

    document.body.prepend(incomingHero);
    if (rendererStarted) return;

    rendererStarted = true;
    const script = document.createElement("script");
    script.src = "https://zensical.org/assets/javascripts/home.3506601b.min.js";
    script.async = true;
    document.head.append(script);
  };

  syncHero();
  document$.subscribe(syncHero);
})();
