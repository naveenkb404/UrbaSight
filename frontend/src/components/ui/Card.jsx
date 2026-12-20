import React from 'react';

export const Card = ({
  children,
  elevated = false,
  interactive = false,
  className = '',
  ...rest
}) => {
  const classes = [
    'us-card',
    elevated ? 'us-card--elevated' : '',
    interactive ? 'us-card--interactive' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div className={classes} {...rest}>
      {children}
    </div>
  );
};

export const CardHeader = ({ children, className = '', ...rest }) => (
  <div className={`us-card__header ${className}`.trim()} {...rest}>
    {children}
  </div>
);

export const CardTitle = ({ children, className = '', as: Component = 'h3', ...rest }) => (
  <Component className={`us-card__title ${className}`.trim()} {...rest}>
    {children}
  </Component>
);

export const CardDescription = ({ children, className = '', ...rest }) => (
  <p className={`us-card__description ${className}`.trim()} {...rest}>
    {children}
  </p>
);

export const CardBody = ({ children, className = '', ...rest }) => (
  <div className={`us-card__body ${className}`.trim()} {...rest}>
    {children}
  </div>
);

export const CardFooter = ({ children, className = '', ...rest }) => (
  <div className={`us-card__footer ${className}`.trim()} {...rest}>
    {children}
  </div>
);
