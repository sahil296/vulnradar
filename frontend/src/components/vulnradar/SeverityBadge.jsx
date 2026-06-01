import { Badge } from '@chakra-ui/react';

const severityConfig = {
  CRITICAL: { colorScheme: 'red', label: 'Critical' },
  HIGH: { colorScheme: 'orange', label: 'High' },
  MEDIUM: { colorScheme: 'yellow', label: 'Medium' },
  LOW: { colorScheme: 'green', label: 'Low' },
  NONE: { colorScheme: 'gray', label: 'None' },
};

export default function SeverityBadge({ severity }) {
  const value = String(severity || 'UNKNOWN').toUpperCase();
  const config = severityConfig[value] || { colorScheme: 'gray', label: value };

  return (
    <Badge colorScheme={config.colorScheme} borderRadius='full' px='3' py='1' textTransform='capitalize'>
      {config.label}
    </Badge>
  );
}
