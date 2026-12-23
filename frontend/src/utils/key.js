let last = 0

/** A key for list items that have no id yet. */
export const newKey = () => `new-${last += 1}`
