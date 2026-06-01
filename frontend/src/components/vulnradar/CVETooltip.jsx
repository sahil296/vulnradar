import React, { cloneElement, useEffect, useState } from 'react';
import {
  Badge,
  Box,
  HStack,
  Link,
  Popover,
  PopoverArrow,
  PopoverBody,
  PopoverContent,
  PopoverTrigger,
  Skeleton,
  Text,
  VStack,
  useColorModeValue,
} from '@chakra-ui/react';
import API_BASE from 'api/config';

const cveCache = new Map();

const SEV = {
  CRITICAL: { scheme: 'red', border: 'red.500', light: 'red.50', dark: 'red.900' },
  HIGH: { scheme: 'orange', border: 'orange.400', light: 'orange.50', dark: 'orange.900' },
  MEDIUM: { scheme: 'yellow', border: 'yellow.500', light: 'yellow.50', dark: 'yellow.900' },
  LOW: { scheme: 'green', border: 'green.500', light: 'green.50', dark: 'green.900' },
  INFO: { scheme: 'blue', border: 'blue.400', light: 'blue.50', dark: 'blue.900' },
};
const sev = (s) => SEV[String(s || '').toUpperCase()] || SEV.INFO;

function scoreColor(score, highThreshold, mediumThreshold) {
  if (score >= highThreshold) return 'red.500';
  if (score >= mediumThreshold) return 'orange.400';
  if (score >= 40) return 'yellow.500';
  return 'green.500';
}

function ScoreBar({ label, value, max = 100, high = 80, medium = 60 }) {
  const trackBg = useColorModeValue('gray.100', 'navy.600');
  const score = Number(value || 0);
  const color = scoreColor(score, high, medium);

  return (
    <Box>
      <HStack justify="space-between" mb={1}>
        <Text fontSize="xs" fontWeight="600" color="gray.500" textTransform="uppercase" letterSpacing="0.06em">
          {label}
        </Text>
        <Text fontSize="sm" fontWeight="800" color={color}>
          {value || 'N/A'} / {max}
        </Text>
      </HStack>
      <Box bg={trackBg} borderRadius="full" h="8px" overflow="hidden">
        <Box
          h="8px"
          borderRadius="full"
          bg={color}
          w={`${Math.min(100, Math.max(0, (score / max) * 100))}%`}
          transition="width 0.6s ease"
        />
      </Box>
    </Box>
  );
}

export default function CVETooltip({ cve_id, finding, children }) {
  const [isLoading, setIsLoading] = useState(Boolean(cve_id && !cveCache.has(cve_id)));
  const [aiSummary, setAiSummary] = useState(cveCache.get(cve_id) || '');
  const cfg = sev(finding?.severity);
  const contentBg = useColorModeValue('white', 'navy.800');
  const borderColor = useColorModeValue('gray.100', 'navy.600');
  const mutedText = useColorModeValue('gray.600', 'gray.300');
  const aiBg = useColorModeValue('purple.50', 'navy.900');
  const fixBg = useColorModeValue('green.50', 'green.900');

  useEffect(() => {
    if (!cve_id || aiSummary || cveCache.has(cve_id)) return;

    let mounted = true;
    setIsLoading(true);
    fetch(`${API_BASE}/ai/search?q=${encodeURIComponent(cve_id)}`)
      .then((response) => response.json())
      .then((data) => {
        const summary = data?.results?.[0]?.snippet || '';
        cveCache.set(cve_id, summary);
        if (mounted) setAiSummary(summary);
      })
      .catch(() => {
        if (mounted) setAiSummary('');
      })
      .finally(() => {
        if (mounted) setIsLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [aiSummary, cve_id]);

  if (!cve_id) return children;

  return (
    <Popover trigger="hover" openDelay={300} isLazy placement="auto">
      <PopoverTrigger>
        {cloneElement(children, {
          onClick: (event) => {
            event.stopPropagation();
            children.props?.onClick?.(event);
          },
        })}
      </PopoverTrigger>
      <PopoverContent
        bg={contentBg}
        borderRadius="20px"
        shadow="0 25px 50px -12px rgba(0,0,0,0.25)"
        border="1px solid"
        borderColor={borderColor}
        maxW="340px"
        p={0}
        overflow="hidden"
        zIndex={2000}
      >
        <PopoverArrow bg={cfg.border} />
        <PopoverBody p={0}>
          <Box bg={cfg.border} px={4} py={3}>
            <HStack justify="space-between">
              <Text fontSize="xs" fontWeight="700" color="white" letterSpacing="0.08em" textTransform="uppercase">
                {finding?.severity || 'INFO'} Severity
              </Text>
              <Badge bg="whiteAlpha.300" color="white" borderRadius="full" fontSize="xs" px={3} fontWeight="700">
                {cve_id}
              </Badge>
            </HStack>
          </Box>

          <Box p={4}>
            <VStack align="stretch" spacing={4}>
              <ScoreBar label="CVSS Score" value={finding?.cvss_score} max={10} high={9} medium={7} />
              <Box>
                <ScoreBar label="VulnRadar Risk" value={finding?.risk_score} />
                {finding?.score_explanation ? (
                  <Text fontSize="10px" color="gray.400" mt={1} lineHeight="1.4">
                    {finding.score_explanation}
                  </Text>
                ) : null}
              </Box>

              <Box bg={aiBg} borderRadius="12px" p={3}>
                <Text fontSize="xs" fontWeight="600" color="brand.400" textTransform="uppercase" letterSpacing="0.06em" mb={2}>
                  AI Summary
                </Text>
                {isLoading ? (
                  <VStack spacing={2} align="stretch">
                    <Skeleton height="12px" borderRadius="full" />
                    <Skeleton height="12px" borderRadius="full" />
                    <Skeleton height="12px" borderRadius="full" w="70%" />
                  </VStack>
                ) : (
                  <Text fontSize="xs" color={mutedText} lineHeight="1.6">
                    {aiSummary || finding?.description || 'No AI summary available.'}
                  </Text>
                )}
              </Box>

              <Box>
                <Text fontSize="xs" fontWeight="600" color="gray.500" textTransform="uppercase" letterSpacing="0.06em" mb={2}>
                  Why This Is Dangerous
                </Text>
                <Text fontSize="xs" color={mutedText} lineHeight="1.6">
                  {finding?.description || 'No additional details available.'}
                </Text>
              </Box>

              <HStack spacing={2} flexWrap="wrap">
                {finding?.actively_exploited ? <Badge colorScheme="red" borderRadius="full" fontSize="xs" px={3} fontWeight="700">Actively Exploited</Badge> : null}
                {finding?.exploit_available ? <Badge colorScheme="orange" borderRadius="full" fontSize="xs" px={3} fontWeight="700">Exploit Available</Badge> : null}
                {finding?.patch_url ? <Badge colorScheme="green" borderRadius="full" fontSize="xs" px={3} fontWeight="700">Patch Available</Badge> : null}
              </HStack>

              {finding?.remediation ? (
                <Box bg={fixBg} borderRadius="12px" p={3}>
                  <Text fontSize="xs" fontWeight="600" color="green.600" textTransform="uppercase" letterSpacing="0.06em" mb={1}>
                    How to Fix
                  </Text>
                  <Text fontSize="xs" color={mutedText} lineHeight="1.6" noOfLines={3}>
                    {finding.remediation}
                  </Text>
                </Box>
              ) : null}

              <Link href={`https://nvd.nist.gov/vuln/detail/${cve_id}`} isExternal fontSize="xs" color="brand.400" fontWeight="600">
                View full CVE on NVD
              </Link>
            </VStack>
          </Box>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
}
