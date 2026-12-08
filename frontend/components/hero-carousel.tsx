"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";

const slides = [
  {
    title: "مراقبت بهتر، زندگی شادتر",
    text: "هر آنچه برای سلامت پت خود نیاز دارید.",
    image: "/landing-cart-1.png",
    className: "slide-one",
  },
  {
    title: "متخصصان در کنار شما",
    text: "با دامپزشکان باتجربه آشنا شوید.",
    image: "/landing-cart-2.png",
    className: "slide-two",
  },
  {
    title: "سلامتی پت شما، اولویت ماست",
    text: "مراقبت حرفه‌ای برای دوستان دوست‌داشتنی شما.",
    image: "/landing-cart-3.png",
    className: "slide-three",
  },
];

export function HeroCarousel() {
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);
  const startX = useRef<number | null>(null);
  const resumeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReducedMotion(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  useEffect(() => {
    if (paused || reducedMotion) return;
    const timer = window.setInterval(
      () => setIndex((value) => (value + 1) % slides.length),
      4500,
    );
    return () => window.clearInterval(timer);
  }, [paused, reducedMotion]);
  useEffect(
    () => () => {
      if (resumeTimer.current) clearTimeout(resumeTimer.current);
    },
    [],
  );
  function interact(action: () => void) {
    action();
    setPaused(true);
    if (resumeTimer.current) clearTimeout(resumeTimer.current);
    resumeTimer.current = setTimeout(() => setPaused(false), 5000);
  }
  function finishSwipe(x: number) {
    if (startX.current === null) return;
    const delta = x - startX.current;
    if (Math.abs(delta) > 40)
      interact(() =>
        setIndex((value) =>
          delta < 0
            ? (value + 1) % slides.length
            : (value + slides.length - 1) % slides.length,
        ),
      );
    startX.current = null;
  }
  return (
    <div
      className="carousel"
      role="region"
      aria-roledescription="carousel"
      aria-label="پیشنهادهای پپیتوس"
      tabIndex={0}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      onKeyDown={(event) => {
        if (event.key === "ArrowLeft")
          interact(() => setIndex((value) => (value + 1) % slides.length));
        if (event.key === "ArrowRight")
          interact(() =>
            setIndex((value) => (value + slides.length - 1) % slides.length),
          );
      }}
      onPointerDown={(event) => {
        startX.current = event.clientX;
      }}
      onPointerUp={(event) => finishSwipe(event.clientX)}
    >
      <div
        className="carousel-track"
        style={{ transform: `translateX(${index * 100}%)` }}
      >
        {slides.map((slide, i) => (
          <div
            className={`slide ${slide.className}`}
            key={slide.title}
            role="group"
            aria-roledescription="slide"
            aria-label={`${i + 1} از ${slides.length}`}
          >
            <Image
              className="slide-image"
              src={slide.image}
              alt=""
              fill
              sizes="(max-width: 700px) 100vw, 45vw"
              priority={i === 0}
            />
            {/* <div className="slide-content">
              <span className="slide-kicker">پپیتوس</span>
              <h2>{slide.title}</h2>
              <p>{slide.text}</p>
            </div> */}
          </div>
        ))}
      </div>
      <div className="dots">
        {slides.map((slide, i) => (
          <button
            key={slide.title}
            className={i === index ? "dot active" : "dot"}
            type="button"
            aria-label={`نمایش اسلاید ${i + 1}`}
            aria-current={i === index}
            onClick={() => interact(() => setIndex(i))}
          />
        ))}
      </div>
      <div className="carousel-controls">
        <button
          type="button"
          onClick={() =>
            interact(() => setIndex((value) => (value + 1) % slides.length))
          }
          aria-label="اسلاید بعدی"
        >
          ←
        </button>
        <button
          type="button"
          onClick={() =>
            interact(() =>
              setIndex((value) => (value + slides.length - 1) % slides.length),
            )
          }
          aria-label="اسلاید قبلی"
        >
          →
        </button>
      </div>
    </div>
  );
}
