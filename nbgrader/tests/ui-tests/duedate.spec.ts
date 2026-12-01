import { expect, test } from '@playwright/test';

// eslint-disable-next-line @typescript-eslint/no-var-requires
const duedate = require('../../server_extensions/formgrader/static/js/duedate.js');

// These test the due date helpers of the formgrader; they don't need a browser.

const NOW = Date.UTC(2026, 11, 1, 12, 0); // 1 December 2026, 12:00 UTC

test.describe('due dates', () => {
  test('a date in a time zone', () => {
    expect(duedate.describeDuedate('2026-12-08T23:59', 'Europe/Madrid', NOW)).toBe(
      'Due Tue, 8 Dec 2026, 23:59 CET (in 7 days)'
    );
  });

  test('summer time is taken into account', () => {
    expect(duedate.localToInstant('2026-07-08T12:00', 'Europe/Madrid')).toBe(Date.UTC(2026, 6, 8, 10, 0));
    expect(duedate.localToInstant('2026-12-08T12:00', 'Europe/Madrid')).toBe(Date.UTC(2026, 11, 8, 11, 0));
    expect(duedate.localToInstant('2026-07-08T12:00', 'America/Los_Angeles')).toBe(Date.UTC(2026, 6, 8, 19, 0));
  });

  test('UTC offsets', () => {
    expect(duedate.localToInstant('2026-12-08T12:00', '+0530')).toBe(Date.UTC(2026, 11, 8, 6, 30));
    expect(duedate.localToInstant('2026-12-08T12:00', '-0300')).toBe(Date.UTC(2026, 11, 8, 15, 0));
    expect(duedate.describeDuedate('2026-12-08T23:59', '+0530', NOW)).toContain('UTC+05:30');
  });

  test('no date, unknown zone, invalid date', () => {
    expect(duedate.describeDuedate('', 'UTC', NOW)).toContain('No due date');
    expect(duedate.describeDuedate('2026-12-08T23:59', 'Mars/Olympus', NOW)).toBe('Unknown time zone: Mars/Olympus');
    expect(duedate.localToInstant('soon', 'UTC')).toBeNull();
    expect(duedate.describeDuedate('soon', 'UTC', NOW)).toBe('');
  });

  test('distance', () => {
    expect(duedate.describeDistance(NOW + 7 * 86400000, NOW)).toBe('in 7 days');
    expect(duedate.describeDistance(NOW + 5 * 3600000, NOW)).toBe('in 5 hours');
    expect(duedate.describeDistance(NOW + 60000, NOW)).toBe('in 1 minute');
    expect(duedate.describeDistance(NOW - 2 * 86400000, NOW)).toBe('2 days ago');
  });

  test('time zone choices: the server first, then UTC, without duplicates', () => {
    expect(duedate.timezoneChoices('Europe/Madrid', ['Asia/Tokyo', 'UTC', 'Africa/Cairo', 'Europe/Madrid'])).toEqual([
      'Europe/Madrid',
      'UTC',
      'Africa/Cairo',
      'Asia/Tokyo'
    ]);
    expect(duedate.timezoneChoices('', [])).toEqual(['UTC']);
  });
});
