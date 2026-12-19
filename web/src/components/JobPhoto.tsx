/**
 * A job's "before" picture: the webcam at the job's first good measurement, with the ash it found outlined in
 * ember by the server. Fetched as a blob (an <img src> cannot send the API token) and freed when the row goes.
 *
 * Data flow: Job.has_photo ──getJobPhoto──▶ object URL ──▶ <img>
 */
import { useEffect, useState } from "react";
import { getJobPhoto } from "../api/client";
import type { Job } from "../api/types";

export function JobPhoto({ job }: { job: Job }) {
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    if (!job.has_photo) return;
    let objectUrl: string | undefined;
    let mounted = true;
    getJobPhoto(job.id)
      .then((blob) => {
        if (!mounted) return;
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      })
      .catch(() => setUrl(undefined)); // no picture: the row reads fine without one
    return () => {
      mounted = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [job.id, job.has_photo]);
  return url ? <img className="job-photo" src={url} alt={`Job ${job.id} at the start, the ash it found outlined`} />
    : <div className="no-photo" aria-hidden="true" />; // a blank keeps every row the same shape
}
