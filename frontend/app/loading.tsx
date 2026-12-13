export default function Loading() {
  return (
    <main className="app-loading" aria-label="در حال بارگذاری">
      <div className="app-loading-orbit" aria-hidden="true" />
      <div className="app-loading-logo-wrap">
        <img className="app-loading-logo" src="/pepitos-icon.png" alt="پپیتوس" />
      </div>
    </main>
  );
}
