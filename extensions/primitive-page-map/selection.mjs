/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy was not distributed with this file, see
 * https://mozilla.org/MPL/2.0/. */

export function targetForLink(map, number) {
  if (!Number.isSafeInteger(number) || number < 1 || number > map.links.length) {
    throw new RangeError("Link number is outside the current page map.");
  }
  return map.links[number - 1][1];
}
