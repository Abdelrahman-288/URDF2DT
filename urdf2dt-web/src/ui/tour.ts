import type { Route } from "../lib/routes";
import { button, esc } from "./dom";

export const TOUR_KEY = "urdf2dt.tour";
const STEPS: Array<{ title: string; text: string; route?: Route }> = [
  { title: "Open a robot", text: "Use Browse to open a .urdf or .xacro file, or start with the sample arm. Next opens the sample for you when no robot is open." },
  { title: "Move it", route: "workspace", text: "Drag the joint sliders, or press Move tool and drag the arm in the 3D view. The DH table is under the sliders." },
  { title: "Put things around it", route: "workspace", text: "Add a table, a wall or a box on the left. Anything the robot touches turns red, and the checks say what it is." },
  { title: "Play a motion", route: "motion", text: "Save two or more poses, then press Compute motion. The robot can go round the obstacles, or move its tool in a straight line." },
  { title: "Share your work", route: "projects", text: "Save the robot and its pose in a project, make a PDF report, or export the robot for other tools. Settings has the full manual, and can tell you about new versions." },
];

/** A small card that walks through the screens; the app stays usable behind it. */
export function startTour(host: HTMLElement, options: { go(route: Route): void; openSample(): Promise<void>; hasRobot(): boolean }): void {
  document.querySelector(".tour")?.remove();
  const card = document.createElement("section");
  card.className = "tour";
  card.setAttribute("aria-label", "Tour");
  host.append(card);
  let at = 0;
  const paint = () => {
    const step = STEPS[at];
    card.innerHTML = `<p class="muted small">Step ${at + 1} of ${STEPS.length}</p><h2>${esc(step.title)}</h2><p>${esc(step.text)}</p>
      <div class="pose-actions">${at > 0 ? button("Back", 'data-tour="-1"') : ""}${button(at === STEPS.length - 1 ? "Finish" : "Next", 'data-tour="1"', "primary")}${button("Close", 'data-tour="0"', "ghost")}</div>`;
  };
  card.addEventListener("click", (event) => {
    const move = (event.target as HTMLElement).closest<HTMLElement>("[data-tour]")?.dataset.tour;
    if (move === undefined) return;
    at += Number(move);
    if (move === "0" || at >= STEPS.length) {
      card.remove();
      return;
    }
    void (async () => {
      if (at > 0 && !options.hasRobot()) await options.openSample();
      const { route } = STEPS[at];
      if (route) options.go(route);
      paint();
    })();
  });
  paint();
}
