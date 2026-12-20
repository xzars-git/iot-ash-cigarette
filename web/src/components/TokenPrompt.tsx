/**
 * Asks for the server's access token when it answers 401. A browser normally gets the token once from a
 * ?token=<token> link (api/client.ts). An installed app on an iPhone has its own storage and no address bar, so it
 * cannot use such a link: it shows this instead. The token is saved in the browser and the page reloads with it.
 * When a token was already saved, the server refused it, and the form says so (the page reloads straight back here).
 */
import { useState, type FormEvent } from "react";
import { apiToken, saveToken } from "../api/client";

export function TokenPrompt() {
  const [token, setToken] = useState("");
  const [refused] = useState(() => apiToken() !== "");
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!token.trim()) return;
    saveToken(token);
    window.location.reload();
  };
  return (
    <form className="token-prompt" onSubmit={submit} aria-labelledby="token-label">
      <label id="token-label" htmlFor="token" role="alert">
        {refused ? "The saved token was not accepted. Type it again." : "This server needs an access token."}
      </label>
      <input id="token" type="password" value={token} onChange={(event) => setToken(event.target.value)}
        autoComplete="off" autoCapitalize="off" spellCheck={false} />
      <button className="button primary" type="submit">Save</button>
    </form>
  );
}
