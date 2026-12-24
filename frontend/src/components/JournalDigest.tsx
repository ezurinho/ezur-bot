import type { JournalDigest as JournalDigestData } from "../api";
import {
  digestDayLabel,
  digestDayLine,
  digestEmptyText,
  digestEntryLine,
  digestHeadline,
  digestNoteCount,
  digestTagChip,
  digestTotalsLine,
  digestWeekLine,
} from "../journalDigest";

const DIGEST_DAYS_SHOWN = 30;
const DIGEST_WEEKS_SHOWN = 12;

/**
 * The Journal tab: notes and results by UTC close day and by week (Monday to
 * Sunday). Days with a note show the note, the tags and the trade result; a
 * day without a note still shows its numbers. The newest days come first.
 */
export function JournalDigest({
  digest,
  loaded,
  error,
  onOpenDay,
}: {
  digest: JournalDigestData | null;
  loaded: boolean;
  error: string | null;
  onOpenDay?: (day: string) => void;
}) {
  if (!digest) {
    return (
      <section className="card journal-digest" data-journal-digest>
        <header className="record-panel-head">
          <h3>journal digest</h3>
        </header>
        <p className="muted small" data-journal-digest-empty>
          {error
            ? "The journal digest could not be loaded."
            : loaded
              ? "No journal data yet."
              : "Reading journal…"}
        </p>
      </section>
    );
  }
  const { totals, tags, weeks, days } = digest;
  const shownDays = days.slice(0, DIGEST_DAYS_SHOWN);
  const shownWeeks = weeks.slice(0, DIGEST_WEEKS_SHOWN);
  const noTrades = totals.trades === 0;
  return (
    <section className="card journal-digest" data-journal-digest>
      <header className="record-panel-head">
        <h3>journal digest</h3>
        <span className="muted small" data-journal-digest-count>
          {digestHeadline(totals)}
        </span>
      </header>
      <p className="journal-digest-totals" data-journal-digest-totals>
        {digestTotalsLine(totals)}
      </p>
      {tags.length > 0 ? (
        <div className="journal-digest-tags" data-journal-digest-tags>
          {tags.map((group) => (
            <span
              key={group.tag}
              className="journal-digest-tag"
              data-journal-digest-tag={group.tag}
            >
              {digestTagChip(group)}
            </span>
          ))}
        </div>
      ) : null}
      {totals.journaled === 0 ? (
        <p className="muted small" data-journal-digest-empty>
          {digestEmptyText(totals)}
        </p>
      ) : null}
      {noTrades ? null : (
        <>
          {shownWeeks.length > 0 ? (
            <div className="journal-digest-weeks" data-journal-digest-weeks>
              <h4>by week</h4>
              {shownWeeks.map((week) => (
                <div
                  key={week.week_start}
                  className="journal-digest-week"
                  data-journal-digest-week={week.week_start}
                >
                  <span className="journal-digest-week-line">{digestWeekLine(week)}</span>
                </div>
              ))}
              {weeks.length > shownWeeks.length ? (
                <p className="muted small" data-journal-digest-weeks-more>
                  newest {shownWeeks.length} of {weeks.length} weeks shown
                </p>
              ) : null}
            </div>
          ) : null}
          {shownDays.length > 0 ? (
            <div className="journal-digest-days" data-journal-digest-days>
              <h4>by day</h4>
              {shownDays.map((day) => (
                <article
                  key={day.date}
                  className="journal-digest-day"
                  data-journal-digest-day={day.date}
                >
                  <header className="journal-digest-day-head">
                    <strong className="journal-digest-day-label" data-journal-digest-day-label>
                      {digestDayLabel(day.date)}
                    </strong>
                    <span className="muted small" data-journal-digest-day-line>
                      {digestDayLine(day)}
                    </span>
                    {day.notes > 0 ? (
                      <span className="journal-digest-day-notes" data-journal-digest-day-notes>
                        {digestNoteCount(day.notes)}
                      </span>
                    ) : null}
                    {onOpenDay ? (
                      <button
                        type="button"
                        className="journal-edit"
                        data-journal-digest-day-open={day.date}
                        onClick={() => onOpenDay(day.date)}
                      >
                        trades
                      </button>
                    ) : null}
                  </header>
                  {day.entries.length > 0 ? (
                    <ul className="journal-digest-entries">
                      {day.entries.map((entry) => (
                        <li
                          key={entry.trade_id}
                          className="journal-digest-entry"
                          data-journal-digest-entry={entry.trade_id}
                        >
                          <span className="journal-digest-entry-line" data-journal-digest-entry-line>
                            {digestEntryLine(entry)}
                          </span>
                          {entry.note ? (
                            <p className="journal-digest-note" data-journal-digest-note>
                              {entry.note}
                            </p>
                          ) : null}
                          {entry.tags.length > 0 ? (
                            <span className="journal-digest-entry-tags">
                              {entry.tags.map((tag) => (
                                <span
                                  key={tag}
                                  className="journal-tag"
                                  data-journal-digest-entry-tag={tag}
                                >
                                  {tag}
                                </span>
                              ))}
                            </span>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </article>
              ))}
              {days.length > shownDays.length ? (
                <p className="muted small" data-journal-digest-days-more>
                  newest {shownDays.length} of {days.length} days shown
                </p>
              ) : null}
            </div>
          ) : null}
        </>
      )}
    </section>
  );
}
