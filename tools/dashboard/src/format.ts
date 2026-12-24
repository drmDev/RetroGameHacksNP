export const number = (n: number) => n.toLocaleString()

/** "+12", "-3" or, when unknown, a dash. */
export const signed = (n: number | null) =>
  n === null ? '–' : n > 0 ? `+${number(n)}` : number(n)

export const shortDay = (day: string) =>
  new Date(day + 'T12:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric' })

export const date = (time: string) => new Date(time).toLocaleDateString(undefined, { dateStyle: 'medium' })

export const dateTime = (time: string) =>
  new Date(time).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
