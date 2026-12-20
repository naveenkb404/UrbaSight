import React, { useId } from 'react';
import { Search, X } from '../Icons';

export const Input = ({
  label,
  hint,
  error,
  required = false,
  id,
  className = '',
  inputClassName = '',
  ...rest
}) => {
  const autoId = useId();
  const fieldId = id || autoId;

  return (
    <div className={`us-field ${className}`.trim()}>
      {label && (
        <label htmlFor={fieldId} className="us-field__label">
          {label}
          {required && <span className="us-field__required">*</span>}
        </label>
      )}
      <input
        id={fieldId}
        required={required}
        aria-invalid={Boolean(error) || undefined}
        className={`us-input ${error ? 'us-input--error' : ''} ${inputClassName}`.trim()}
        {...rest}
      />
      {error ? (
        <span className="us-field__error" role="alert">
          {error}
        </span>
      ) : hint ? (
        <span className="us-field__hint">{hint}</span>
      ) : null}
    </div>
  );
};

export const Select = ({
  label,
  hint,
  error,
  required = false,
  options = [],
  placeholder,
  id,
  className = '',
  selectClassName = '',
  children,
  ...rest
}) => {
  const autoId = useId();
  const fieldId = id || autoId;

  return (
    <div className={`us-field ${className}`.trim()}>
      {label && (
        <label htmlFor={fieldId} className="us-field__label">
          {label}
          {required && <span className="us-field__required">*</span>}
        </label>
      )}
      <select
        id={fieldId}
        required={required}
        aria-invalid={Boolean(error) || undefined}
        className={`us-select ${error ? 'us-select--error' : ''} ${selectClassName}`.trim()}
        {...rest}
      >
        {placeholder && (
          <option value="" disabled>
            {placeholder}
          </option>
        )}
        {options.map((opt) => (
          <option key={opt.value} value={opt.value} disabled={opt.disabled}>
            {opt.label}
          </option>
        ))}
        {children}
      </select>
      {error ? (
        <span className="us-field__error" role="alert">
          {error}
        </span>
      ) : hint ? (
        <span className="us-field__hint">{hint}</span>
      ) : null}
    </div>
  );
};

export const SearchField = ({
  value = '',
  onChange,
  onClear,
  placeholder = 'Search projects, districts, or codes...',
  ariaLabel = 'Search',
  className = '',
  ...rest
}) => {
  const hasValue = Boolean(value);

  return (
    <div className={`us-search ${className}`.trim()}>
      <span className="us-search__icon" aria-hidden="true">
        <Search size={16} />
      </span>
      <input
        type="search"
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        aria-label={ariaLabel}
        className="us-input us-search__input"
        {...rest}
      />
      {hasValue && onClear && (
        <button
          type="button"
          className="us-search__clear"
          onClick={onClear}
          aria-label="Clear search"
        >
          <X size={14} />
        </button>
      )}
    </div>
  );
};

export const Textarea = ({
  label,
  hint,
  error,
  required = false,
  id,
  className = '',
  textareaClassName = '',
  rows = 3,
  ...rest
}) => {
  const autoId = useId();
  const fieldId = id || autoId;

  return (
    <div className={`us-field ${className}`.trim()}>
      {label && (
        <label htmlFor={fieldId} className="us-field__label">
          {label}
          {required && <span className="us-field__required">*</span>}
        </label>
      )}
      <textarea
        id={fieldId}
        rows={rows}
        required={required}
        aria-invalid={Boolean(error) || undefined}
        className={`us-input ${error ? 'us-input--error' : ''} ${textareaClassName}`.trim()}
        style={{ height: 'auto', minHeight: '76px', paddingTop: '8px', paddingBottom: '8px', resize: 'vertical' }}
        {...rest}
      />
      {error ? (
        <span className="us-field__error" role="alert">
          {error}
        </span>
      ) : hint ? (
        <span className="us-field__hint">{hint}</span>
      ) : null}
    </div>
  );
};
