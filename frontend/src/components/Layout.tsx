// Shared page layout: header + content area + footer
export default function Layout({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="layout">
      <header>
        <span className="brand">AI Sales Agency — <span>{title}</span></span>
        <span className="status-chip">Week 2 · CRM</span>
      </header>
      <main>
        {children}
      </main>
      <footer>
        AI Sales Agency · CRM integration · No calls, outreach, or payments
      </footer>
    </div>
  );
}

