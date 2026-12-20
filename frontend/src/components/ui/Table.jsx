import React from 'react';
import { EmptyState, Skeleton } from './Feedback';

/**
 * Reusable accessible DataTable primitive with loading & empty states.
 * columns: [{ key, label, render?: (row) => node, align?: 'left'|'right' }]
 */
export const DataTable = ({
  columns = [],
  rows = [],
  rowKey = 'id',
  loading = false,
  skeletonRows = 4,
  emptyTitle = 'No records found',
  emptyDescription = 'Adjust filters or add new records to populate this table.',
  onRowClick = null,
  className = '',
}) => {
  if (!loading && rows.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }

  return (
    <div className={`us-table-wrap ${className}`.trim()}>
      <table className="us-table">
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} style={col.align ? { textAlign: col.align } : undefined}>
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {loading
            ? Array.from({ length: skeletonRows }).map((_, rIdx) => (
                <tr key={`sk-${rIdx}`}>
                  {columns.map((col) => (
                    <td key={col.key}>
                      <Skeleton height="14px" width="75%" />
                    </td>
                  ))}
                </tr>
              ))
            : rows.map((row, rIdx) => {
                const key = typeof rowKey === 'function' ? rowKey(row) : row[rowKey] ?? rIdx;
                return (
                  <tr
                    key={key}
                    onClick={onRowClick ? () => onRowClick(row) : undefined}
                    style={onRowClick ? { cursor: 'pointer' } : undefined}
                  >
                    {columns.map((col) => (
                      <td key={col.key} style={col.align ? { textAlign: col.align } : undefined}>
                        {col.render ? col.render(row) : row[col.key] ?? '—'}
                      </td>
                    ))}
                  </tr>
                );
              })}
        </tbody>
      </table>
    </div>
  );
};

export const TableContainer = ({ children, className = '', ...props }) => (
  <div className={`us-table-wrap ${className}`.trim()} {...props}>
    {children}
  </div>
);

export const Table = ({ children, className = '', ...props }) => (
  <table className={`us-table ${className}`.trim()} {...props}>
    {children}
  </table>
);

export const TableHead = ({ children, ...props }) => <thead {...props}>{children}</thead>;
export const TableBody = ({ children, ...props }) => <tbody {...props}>{children}</tbody>;
export const TableRow = ({ children, ...props }) => <tr {...props}>{children}</tr>;
export const TableHeaderCell = ({ children, ...props }) => <th {...props}>{children}</th>;
export const TableCell = ({ children, ...props }) => <td {...props}>{children}</td>;
