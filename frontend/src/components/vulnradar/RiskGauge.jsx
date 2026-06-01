import { CircularProgress, CircularProgressLabel, Text, VStack } from '@chakra-ui/react';

const getColor = (score) => {
  if (score >= 80) return 'red.400';
  if (score >= 60) return 'orange.400';
  if (score >= 40) return 'yellow.400';
  return 'green.400';
};

export default function RiskGauge({ score = 0, label = 'Risk Score' }) {
  const value = Number.isFinite(Number(score)) ? Number(score) : 0;

  return (
    <VStack spacing='2'>
      <CircularProgress value={value} max={100} size='130px' thickness='8px' color={getColor(value)}>
        <CircularProgressLabel fontSize='2xl' fontWeight='bold'>{value.toFixed(0)}</CircularProgressLabel>
      </CircularProgress>
      <Text fontSize='sm' color='secondaryGray.500'>{label}</Text>
    </VStack>
  );
}
