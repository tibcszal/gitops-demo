// Shows one day's figures under the pointer, or with the arrow keys.
const chart = document.getElementById("chart");
const plot = chart.querySelector(".plot");
const cursor = chart.querySelector(".cursor");
const tip = chart.querySelector(".tip");
const days = [...chart.querySelectorAll("li")].map((li) => li.dataset);
const [value, count, date] = tip.children;
let current = days.length - 1;

function show(index) {
  current = Math.max(0, Math.min(days.length - 1, index));
  const d = days[current];
  cursor.hidden = tip.hidden = false;
  cursor.style.left = `${d.x}%`;
  cursor.firstElementChild.style.top = `${d.y}%`;
  value.textContent = d.value;
  count.textContent = d.count;
  date.textContent = d.day;
  const onRight = d.x > 50;
  tip.style.left = onRight ? "" : `calc(${d.x}% + 12px)`;
  tip.style.right = onRight ? `calc(${100 - d.x}% + 12px)` : "";
}

function hide() {
  cursor.hidden = tip.hidden = true;
}

plot.addEventListener("pointermove", (e) => {
  const box = plot.getBoundingClientRect();
  show(Math.round(((e.clientX - box.left) / box.width) * (days.length - 1)));
});
plot.addEventListener("pointerleave", hide);
chart.addEventListener("focus", () => {
  if (chart.matches(":focus-visible")) show(current);
});
chart.addEventListener("blur", hide);
chart.addEventListener("keydown", (e) => {
  const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
  if (!step) return;
  e.preventDefault();
  show(current + step);
});
