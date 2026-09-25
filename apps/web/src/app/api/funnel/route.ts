import { NextResponse } from "next/server";

const allowedEvents = new Set([
  "homepage_cta_clicked",
  "preview_started",
  "preview_completed",
  "signup_started",
  "signup_completed",
  "first_content_added",
  "first_script_produced",
  "return_visit",
]);

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as {
      event?: unknown;
      context?: { surface?: unknown; method?: unknown };
    };
    if (typeof body.event !== "string" || !allowedEvents.has(body.event)) {
      return NextResponse.json({ error: "Unsupported event" }, { status: 400 });
    }

    const context = body.context ?? {};
    const safeContext = {
      surface: typeof context.surface === "string" ? context.surface.slice(0, 30) : undefined,
      method: typeof context.method === "string" ? context.method.slice(0, 30) : undefined,
    };

    // Structured logs make the small pre-account funnel inspectable without collecting text or identifiers.
    console.info("creatoros_funnel", JSON.stringify({ event: body.event, context: safeContext }));
    return NextResponse.json({ ok: true }, { status: 202 });
  } catch {
    return NextResponse.json({ error: "Invalid event" }, { status: 400 });
  }
}
