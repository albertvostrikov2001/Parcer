// Minimal client-side helpers. HTMX handles live progress polling.
document.addEventListener("DOMContentLoaded", () => {
  // Confirm destructive actions (cancel).
  document.querySelectorAll('form[action$="/cancel"]').forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (!confirm("Отменить задачу? Это действие нельзя отменить.")) {
        e.preventDefault();
      }
    });
  });
});
