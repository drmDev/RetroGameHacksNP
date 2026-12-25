import * as Select from '@radix-ui/react-select'
import styles from './Dropdown.module.css'

type Props = {
  label: string
  value: string
  options: { value: string; label: string }[]
  onChange: (value: string) => void
}

// Radix does the hard parts (keyboard, focus, screen readers, placing the list)
// and has no looks of its own: those are all in Dropdown.module.css.
export function Dropdown({ label, value, options, onChange }: Props) {
  return (
    <div className={styles.dropdown}>
      <span className={styles.label}>{label}</span>
      <Select.Root value={value} onValueChange={onChange}>
        <Select.Trigger className={styles.trigger} aria-label={label}>
          <Select.Value />
          <Select.Icon />
        </Select.Trigger>
        <Select.Portal>
          <Select.Content className={styles.list} position="popper" sideOffset={6}>
            <Select.Viewport>
              {/* A list becomes elements with map. The key tells React which item is which. */}
              {options.map((option) => (
                <Select.Item key={option.value} value={option.value} className={styles.item}>
                  <Select.ItemText>{option.label}</Select.ItemText>
                </Select.Item>
              ))}
            </Select.Viewport>
          </Select.Content>
        </Select.Portal>
      </Select.Root>
    </div>
  )
}
