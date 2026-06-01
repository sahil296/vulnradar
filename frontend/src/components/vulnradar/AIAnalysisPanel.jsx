import React from 'react';
import { Badge, Box, Flex, HStack, Skeleton, Text, VStack, useColorModeValue } from '@chakra-ui/react';

function BrainIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="20" height="20">
      <path d="M12 2a4 4 0 0 1 4 4v1a4 4 0 0 1-4 4 4 4 0 0 1-4-4V6a4 4 0 0 1 4-4z" />
      <path d="M8 11v2a4 4 0 0 0 8 0v-2" />
      <path d="M12 17v5M9 22h6" />
    </svg>
  );
}

export default function AIAnalysisPanel({ aiAnalysis, isLoading }) {
  const panelBg = useColorModeValue('purple.50', 'navy.900');
  const cardBg = useColorModeValue('white', 'navy.800');
  const titleColor = useColorModeValue('gray.800', 'white');
  const bodyColor = useColorModeValue('gray.600', 'gray.300');

  return (
    <Box bg={panelBg} borderRadius="20px" p={5} borderLeft="4px solid" borderColor="brand.400">
      <HStack mb={4} justify="space-between">
        <HStack spacing={3}>
          <Box w="36px" h="36px" borderRadius="12px" bg="brand.400" display="flex" alignItems="center" justifyContent="center" color="white">
            <BrainIcon />
          </Box>
          <VStack align="start" spacing={0}>
            <Text fontWeight="700" fontSize="sm" color={titleColor}>AI Analysis</Text>
            <Text fontSize="xs" color="gray.500">Powered by Custom Agent</Text>
          </VStack>
        </HStack>
        <Badge colorScheme="purple" borderRadius="full" fontSize="xs" px={3} fontWeight="700">Custom Agent</Badge>
      </HStack>

      {isLoading ? (
        <VStack spacing={3} align="stretch">
          <Skeleton height="16px" borderRadius="full" />
          <Skeleton height="16px" borderRadius="full" />
          <Skeleton height="16px" borderRadius="full" w="60%" />
        </VStack>
      ) : aiAnalysis ? (
        <>
          <Text fontSize="sm" color={bodyColor} lineHeight="1.7" mb={5}>
            {aiAnalysis.summary}
          </Text>

          {aiAnalysis.attack_chains?.length > 0 ? (
            <Box mb={5}>
              <Text fontSize="xs" fontWeight="600" color="gray.500" textTransform="uppercase" letterSpacing="0.08em" mb={3}>
                Attack Chains Detected
              </Text>
              <VStack align="stretch" spacing={2}>
                {aiAnalysis.attack_chains.map((chain, i) => (
                  <HStack
                    key={`${chain.name}-${i}`}
                    bg={cardBg}
                    borderRadius="14px"
                    p={3}
                    spacing={3}
                    borderLeft="3px solid"
                    borderColor={chain.severity === 'CRITICAL' ? 'red.500' : 'orange.400'}
                  >
                    <VStack align="start" spacing={0} flex={1}>
                      <Text fontSize="sm" fontWeight="700" color={titleColor}>{chain.name}</Text>
                      <Text fontSize="xs" color="gray.500" lineHeight="1.5">{chain.description}</Text>
                    </VStack>
                    <Badge colorScheme={chain.severity === 'CRITICAL' ? 'red' : 'orange'} borderRadius="full" fontSize="xs" flexShrink={0} px={3} fontWeight="700">
                      +{chain.risk_boost}
                    </Badge>
                  </HStack>
                ))}
              </VStack>
            </Box>
          ) : null}

          {aiAnalysis.priority_fixes?.length > 0 ? (
            <Box>
              <Text fontSize="xs" fontWeight="600" color="gray.500" textTransform="uppercase" letterSpacing="0.08em" mb={3}>
                Priority Fixes
              </Text>
              <VStack align="stretch" spacing={2}>
                {aiAnalysis.priority_fixes.map((fix, i) => (
                  <HStack key={`${String(fix)}-${i}`} spacing={3} align="start">
                    <Flex w="22px" h="22px" borderRadius="full" bg="brand.400" color="white" fontSize="10px" fontWeight="800" align="center" justify="center" flexShrink={0} mt="2px">
                      {i + 1}
                    </Flex>
                    <Text fontSize="sm" color={bodyColor} lineHeight="1.6">
                      {typeof fix === 'string' ? fix : JSON.stringify(fix)}
                    </Text>
                  </HStack>
                ))}
              </VStack>
            </Box>
          ) : null}
        </>
      ) : (
        <Text fontSize="sm" color="gray.500" textAlign="center" py={4}>
          Run AI Analysis to get an executive summary, attack chain detection, and prioritised remediation steps.
        </Text>
      )}
    </Box>
  );
}
