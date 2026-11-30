import { type ReactNode, memo } from 'react';

interface TactileSwitchProps {
  id: string;
  checked: boolean;
  disabled?: boolean;
  label: string;
  description?: string;
  icon?: ReactNode;
  onChange: (next: boolean) => void;
}

export const TactileSwitch = memo(function TactileSwitch({
  id,
  checked,
  disabled = false,
  label,
  description,
  icon,
  onChange,
}: TactileSwitchProps) {
  const labelId = `${id}-label`;
  const descId = `${id}-desc`;

  return (
    <div className="flex items-center justify-between gap-4 py-3.5 first:pt-1 last:pb-1">
      <div className="flex items-start gap-3 min-w-0">
        {icon && (
          <span className="mt-0.5 shrink-0 text-[#755C2E]" aria-hidden="true">
            {icon}
          </span>
        )}
        <div className="min-w-0">
          <label
            id={labelId}
            htmlFor={id}
            className={`block text-[14px] font-medium leading-snug text-[#1C1915] ${
              disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'
            }`}
          >
            {label}
          </label>
          {description && (
            <p id={descId} className="mt-0.5 text-[12.5px] leading-relaxed text-[#5C5449]">
              {description}
            </p>
          )}
        </div>
      </div>

      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={labelId}
        aria-describedby={description ? descId : undefined}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`relative inline-flex h-[26px] w-[46px] shrink-0 items-center rounded-full border transition-colors duration-150 ease-out ${
          disabled ? 'opacity-45 cursor-not-allowed' : 'cursor-pointer'
        } ${
          checked
            ? 'bg-[#B69A63] border-[#755C2E]'
            : 'bg-[#EFE3CC] border-[#D3C2A3] hover:border-[#B69A63]'
        }`}
      >
        <span
          aria-hidden="true"
          className={`inline-block h-[18px] w-[18px] rounded-full bg-[#FFFDF9] border border-[#755C2E]/40 transition-transform duration-150 ease-out ${
            checked ? 'translate-x-[23px]' : 'translate-x-[3px]'
          }`}
        />
      </button>
    </div>
  );
});
