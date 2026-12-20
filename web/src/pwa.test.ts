import { existsSync, readFileSync } from "node:fs";
import vm from "node:vm";
import { describe, expect, it } from "vitest";

const publicFile = (path: string) => new URL(`../public/${path.replace(/^\//, "")}`, import.meta.url);
const manifest = JSON.parse(readFileSync(publicFile("manifest.webmanifest"), "utf-8"));
const pngSize = (path: string) => {
  const bytes = readFileSync(publicFile(path)); // PNG: width and height are 4-byte numbers at bytes 16 and 20
  return `${bytes.readUInt32BE(16)}x${bytes.readUInt32BE(20)}`;
};

describe("installable app", () => {
  it("has what a phone needs to offer Install: a name, a start page, full-screen display, 192 and 512 icons", () => {
    expect(manifest).toMatchObject({ name: expect.any(String), start_url: "/", display: "standalone" });
    const sizes = manifest.icons.map((icon: { sizes: string; purpose: string }) => `${icon.sizes} ${icon.purpose}`);
    expect(sizes).toEqual(expect.arrayContaining(["192x192 any", "512x512 any", "512x512 maskable"]));
  });

  it("is wired into the page: manifest link, phone icon, theme colour, and a registration in main.tsx", () => {
    const html = readFileSync(new URL("../index.html", import.meta.url), "utf-8");
    expect(html).toContain('rel="manifest" href="/manifest.webmanifest"');
    expect(html).toContain('rel="apple-touch-icon" href="/icons/apple-touch-icon.png"');
    expect(html).toContain(`name="theme-color" content="${manifest.theme_color}"`);
    expect(pngSize("icons/apple-touch-icon.png")).toBe("180x180");
    expect(readFileSync(new URL("./main.tsx", import.meta.url), "utf-8")).toContain('register("/sw.js")');
  });

  it("points every icon at a file, and each PNG is really the size it says", () => {
    for (const icon of manifest.icons as { src: string; sizes: string; type: string }[]) {
      expect(existsSync(publicFile(icon.src)), icon.src).toBe(true);
      if (icon.type === "image/png") expect(pngSize(icon.src), icon.src).toBe(icon.sizes);
    }
  });
});

/**
 * Runs the real public/sw.js in a sandbox with a fake cache store and a fake network, because a browser test needs
 * HTTPS or localhost and a browser that runs service workers. Knobs: `network.online`, `.status`, `.version` (the body
 * changes with it, so a refresh is visible), `.contentType`; `setDiskFull`.
 */
function loadWorker() {
  const listeners: Record<string, (event: any) => void> = {};
  const stores = new Map<string, Map<string, Response>>();
  const pending: Promise<unknown>[] = [];
  const network = { online: true, status: 200, version: 1, contentType: "text/html", redirected: false, requests: [] as string[] };
  const flags = { diskFull: false, skipped: false, claimed: false };
  const key = (request: unknown) => new URL(typeof request === "string" ? request : (request as Request).url, "http://app.test").href;
  const fakeFetch = async (request: unknown) => {
    network.requests.push(key(request));
    if (!network.online) throw new TypeError("offline");
    const reply = new Response(`v${network.version}: ${key(request)}`, { status: network.status, headers: { "content-type": network.contentType } });
    return network.redirected ? Object.defineProperty(reply, "redirected", { value: true }) : reply; // a Response cannot be built redirected
  };
  const openCache = async (name: string) => {
    if (!stores.has(name)) stores.set(name, new Map());
    const store = stores.get(name)!;
    return {
      put: async (request: unknown, reply: Response) => {
        if (flags.diskFull) throw new Error("QuotaExceededError");
        store.set(key(request), reply);
      },
      match: async (request: unknown) => store.get(key(request))?.clone(),
      add: async (request: unknown) => void store.set(key(request), await fakeFetch(request)),
    };
  };
  const caches = { open: openCache, keys: async () => [...stores.keys()], delete: async (name: string) => stores.delete(name) };
  const self = {
    location: { origin: "http://app.test" },
    addEventListener: (type: string, listener: (event: any) => void) => (listeners[type] = listener),
    skipWaiting: async () => void (flags.skipped = true),
    clients: { claim: async () => void (flags.claimed = true) },
  };
  vm.runInNewContext(readFileSync(publicFile("sw.js"), "utf-8"), { self, caches, fetch: fakeFetch, URL, Response, Promise });

  const waitUntil = (work: Promise<unknown>) => void pending.push(work);
  /** Fires a fetch event → the worker's answer text, "error" when it fails, or "browser" when it left the request alone. */
  const ask = async (url: string, { method = "GET", mode = "no-cors" } = {}) => {
    let answer: Promise<Response> | undefined;
    const request = { url: url.startsWith("http") ? url : `http://app.test${url}`, method, mode };
    listeners.fetch({ request, respondWith: (reply: Promise<Response>) => (answer = reply), waitUntil });
    if (!answer) return "browser";
    return answer.then((reply) => (reply.type === "error" ? "error" : reply.text()), () => "error");
  };
  /** Fires a lifecycle event and waits for the work it hands to waitUntil. */
  const fire = (type: "install" | "activate") => new Promise<void>((done) => listeners[type]({ waitUntil: (work: Promise<unknown>) => void work.then(() => done()) }));
  const kept = (path: string) => stores.get("ash-app-v1")?.get(`http://app.test${path}`);
  return { stores, network, flags, ask, fire, kept, caches, held: () => pending.length, settle: () => Promise.all(pending.splice(0)) };
}

describe("service worker", () => {
  it("leaves the server's data, and any address opened in a tab, to the browser", async () => {
    const worker = loadWorker();
    for (const live of ["/api/status", "/api/jobs/3/photo.jpg", "/api/frame.jpg", "/ws"]) {
      expect(await worker.ask(live), live).toBe("browser");
    }
    expect(await worker.ask("/api/jobs", { method: "POST" })).toBe("browser");
    expect(await worker.ask("http://other.test/assets/x.js")).toBe("browser");
    // opening a private picture or the API docs in a tab is a navigation: it must not become the cached app page
    for (const tab of ["/api/jobs/3/photo.jpg", "/api/frame.jpg", "/api/status", "/docs"]) {
      expect(await worker.ask(tab, { mode: "navigate" }), tab).toBe("browser");
    }
    expect(worker.network.requests).toEqual([]);
    expect(worker.stores.size).toBe(0);
  });

  it("opens the page offline from the copy it kept the last time it was online", async () => {
    const worker = loadWorker();
    expect(await worker.ask("/?token=abc", { mode: "navigate" })).toContain("v1:");
    expect(worker.kept("/")).toBeDefined(); // kept under "/", whatever the address said
    worker.network.online = false;
    expect(await worker.ask("/#deck/3", { mode: "navigate" })).toContain("v1:");
  });

  it("keeps only a real page: not an error, not something that is not HTML", async () => {
    const worker = loadWorker();
    worker.network.status = 404;
    await worker.ask("/", { mode: "navigate" });
    worker.network.status = 200;
    worker.network.contentType = "application/json";
    await worker.ask("/", { mode: "navigate" });
    expect(worker.kept("/")).toBeUndefined();
  });

  it("falls back to the kept page while the server answers 5xx", async () => {
    const worker = loadWorker();
    await worker.ask("/", { mode: "navigate" });
    worker.network.status = 503;
    worker.network.version = 2;
    expect(await worker.ask("/", { mode: "navigate" })).toContain("v1:"); // the kept page, not the 503
  });

  it("shows the 5xx itself when it has no kept page to fall back to", async () => {
    const worker = loadWorker();
    worker.network.status = 503;
    expect(await worker.ask("/", { mode: "navigate" })).toContain("v1:"); // the reply from the network, status 503
    expect(worker.kept("/")).toBeUndefined();
  });

  it("still shows the new page when the cache cannot be written (a full disk is not an outage)", async () => {
    const worker = loadWorker();
    await worker.ask("/", { mode: "navigate" });
    worker.flags.diskFull = true;
    worker.network.version = 2;
    expect(await worker.ask("/", { mode: "navigate" })).toContain("v2:");
  });

  it("answers a page with an error, not a crash, when offline with nothing kept", async () => {
    const worker = loadWorker();
    worker.network.online = false;
    expect(await worker.ask("/", { mode: "navigate" })).toBe("error");
  });

  it("serves a static file from the cache and refreshes it in the background", async () => {
    const worker = loadWorker();
    expect(await worker.ask("/fonts/a.woff2")).toContain("v1:");
    worker.network.version = 2;
    expect(await worker.ask("/fonts/a.woff2")).toContain("v1:"); // the kept copy answers at once...
    expect(worker.held()).toBe(1); // ...and the worker is told to stay alive until the refresh is stored
    await worker.settle();
    expect(worker.network.requests.filter((url) => url.endsWith("a.woff2"))).toHaveLength(2); // ...a refresh was fetched...
    expect(await worker.ask("/fonts/a.woff2")).toContain("v2:"); // ...and stored for next time
  });

  it("serves a kept static file offline, and fails honestly for one it never kept", async () => {
    const worker = loadWorker();
    await worker.ask("/assets/app-1.js");
    worker.network.online = false;
    expect(await worker.ask("/assets/app-1.js")).toContain("v1:");
    await worker.settle(); // the failed refresh is swallowed, not an unhandled rejection
    expect(await worker.ask("/assets/never-seen.js")).toBe("error");
  });

  it("does not keep a redirected reply (a page cannot be answered with one)", async () => {
    const worker = loadWorker();
    worker.network.redirected = true;
    await worker.ask("/assets/moved.js");
    await worker.ask("/", { mode: "navigate" });
    expect(worker.kept("/assets/moved.js")).toBeUndefined();
    expect(worker.kept("/")).toBeUndefined();
  });

  it("does not keep a 404 as a file", async () => {
    const worker = loadWorker();
    worker.network.status = 404;
    await worker.ask("/models/missing.glb");
    expect(worker.kept("/models/missing.glb")).toBeUndefined();
  });

  it("keeps the page for offline use as soon as it is installed, and takes over open tabs", async () => {
    const worker = loadWorker();
    await worker.fire("install");
    expect(worker.kept("/")).toBeDefined();
    expect(worker.flags.skipped).toBe(true);
    await worker.fire("activate");
    expect(worker.flags.claimed).toBe(true);
  });

  it("drops its own older caches when it takes over, and leaves other caches on the origin alone", async () => {
    const worker = loadWorker();
    await worker.caches.open("ash-app-v0");
    await worker.caches.open("some-other-app");
    await worker.fire("activate");
    expect(await worker.caches.keys()).toEqual(["some-other-app"]);
  });
});
