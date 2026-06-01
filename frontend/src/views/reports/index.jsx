import React, { useEffect, useState } from 'react';
import {
  Accordion,
  AccordionButton,
  AccordionIcon,
  AccordionItem,
  AccordionPanel,
  Alert,
  AlertIcon,
  Badge,
  Box,
  Button,
  Flex,
  HStack,
  Heading,
  Link,
  SimpleGrid,
  Spinner,
  Text,
  VStack,
  useColorModeValue,
} from '@chakra-ui/react';
import { useNavigate, useParams } from 'react-router-dom';
import AIAnalysisPanel from 'components/vulnradar/AIAnalysisPanel';
import CVETooltip from 'components/vulnradar/CVETooltip';
import RiskGauge from 'components/vulnradar/RiskGauge';
import API_BASE from 'api/config';
import { getScanReport, getScanStatus, listScans } from 'api/vulnradar';

const SEV = {
  CRITICAL: { scheme: 'red', border: 'red.500', light: 'red.50', dark: 'red.900' },
  HIGH: { scheme: 'orange', border: 'orange.400', light: 'orange.50', dark: 'orange.900' },
  MEDIUM: { scheme: 'yellow', border: 'yellow.500', light: 'yellow.50', dark: 'yellow.900' },
  LOW: { scheme: 'green', border: 'green.500', light: 'green.50', dark: 'green.900' },
  INFO: { scheme: 'blue', border: 'blue.400', light: 'blue.50', dark: 'blue.900' },
};
const sev = (s) => SEV[String(s || '').toUpperCase()] || SEV.INFO;

function BrainIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="16" height="16">
      <path d="M12 2a4 4 0 0 1 4 4v1a4 4 0 0 1-4 4 4 4 0 0 1-4-4V6a4 4 0 0 1 4-4z" />
      <path d="M8 11v2a4 4 0 0 0 8 0v-2" />
      <path d="M12 17v5M9 22h6" />
    </svg>
  );
}

function CardBox({ children, ...props }) {
  const bg = useColorModeValue('white', 'navy.800');
  return (
    <Box bg={bg} borderRadius="20px" shadow="14px 17px 40px 4px rgba(112,144,176,0.08)" p={5} border="none" {...props}>
      {children}
    </Box>
  );
}

function LoadingState() {
  return (
    <Flex justify="center" align="center" py={20}>
      <Spinner size="xl" color="brand.400" thickness="3px" speed="0.65s" />
    </Flex>
  );
}

function EmptyState({ heading, subtext }) {
  const bg = useColorModeValue('gray.100', 'navy.700');
  return (
    <Flex direction="column" align="center" justify="center" py={20} gap={3}>
      <Box w="64px" h="64px" borderRadius="20px" bg={bg} display="flex" alignItems="center" justifyContent="center" color="gray.400">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="28" height="28">
          <path d="M7 3h7l5 5v13H7z" />
          <path d="M14 3v5h5M9 13h8M9 17h6" />
        </svg>
      </Box>
      <Text fontWeight="700" color="gray.500">{heading}</Text>
      <Text fontSize="sm" color="gray.400">{subtext}</Text>
    </Flex>
  );
}

function Stat({ label, value, accent }) {
  const textColor = useColorModeValue('gray.800', 'white');
  return (
    <CardBox>
      <Text fontSize="2xl" fontWeight="800" color={accent || textColor}>{value}</Text>
      <Text fontSize="xs" fontWeight="600" letterSpacing="0.08em" textTransform="uppercase" color="gray.500">{label}</Text>
    </CardBox>
  );
}

function Label({ children }) {
  return (
    <Text fontSize="xs" fontWeight="600" letterSpacing="0.08em" textTransform="uppercase" color="gray.500" mb={1}>
      {children}
    </Text>
  );
}

function scoreColor(score) {
  if (score >= 80) return 'red.500';
  if (score >= 60) return 'orange.400';
  if (score >= 40) return 'yellow.500';
  return 'green.500';
}

export default function ReportViewer() {
  const { scanId } = useParams();
  const [report, setReport] = useState(null);
  const [status, setStatus] = useState(null);
  const [scans, setScans] = useState([]);
  const [aiStatus, setAiStatus] = useState('unavailable');
  const [aiAnalysis, setAiAnalysis] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();
  const panelBg = useColorModeValue('gray.50', 'navy.900');
  const textColor = useColorModeValue('gray.800', 'white');
  const mutedText = useColorModeValue('gray.600', 'gray.300');
  const trackBg = useColorModeValue('gray.100', 'navy.600');
  const remediationBg = useColorModeValue('green.50', 'green.900');
  const accordionBorder = useColorModeValue('gray.100', 'navy.700');

  useEffect(() => {
    listScans().then(setScans).catch(() => setScans([]));
  }, []);

  useEffect(() => {
    if (!scanId) return undefined;
    (async () => {
      try {
        setLoading(true);
        setError('');
        setAiAnalysis(null);
        const [scanStatus, scanReport, statusResponse] = await Promise.all([
          getScanStatus(scanId).catch(() => null),
          getScanReport(scanId).catch(() => null),
          fetch(`${API_BASE}/ai/status`).then((r) => r.json()).catch(() => ({ status: 'unavailable' })),
        ]);
        setStatus(scanStatus);
        setReport(scanReport);
        setAiStatus(statusResponse.status || 'unavailable');
      } catch (err) {
        setError(err.message || 'Unable to load report');
      } finally {
        setLoading(false);
      }
    })();
    return undefined;
  }, [scanId]);

  const runAIAnalysis = async () => {
    if (!scanId || aiStatus !== 'ready') return;
    setAiLoading(true);
    try {
      const response = await fetch(`${API_BASE}/ai/analyze/${scanId}`, { method: 'POST' });
      setAiAnalysis(await response.json());
    } catch {
      setAiAnalysis({ summary: 'AI service temporarily unavailable.', attack_chains: [], priority_fixes: [] });
    } finally {
      setAiLoading(false);
    }
  };

  const askAI = (finding) => {
    window.dispatchEvent(new CustomEvent('vulnradar-ai-prefill', {
      detail: { message: `Explain ${finding.cve_id || finding.service} and how to fix it` },
    }));
  };

  if (!scanId) {
    const completed = scans.filter((scan) => scan.status === 'completed');
    return (
      <Box pt={{ base: '130px', md: '80px', xl: '80px' }}>
        <Box mb={6}>
          <Heading size="lg" fontWeight="800" letterSpacing="-0.03em">Reports</Heading>
          <Text fontSize="sm" color="gray.500" mt={1}>Completed vulnerability reports</Text>
        </Box>
        <SimpleGrid columns={{ base: 1, md: 2, xl: 3 }} spacing={5}>
          {completed.length === 0 ? <CardBox><EmptyState heading="No completed reports" subtext="Run a scan to generate a report." /></CardBox> : completed.map((scan) => {
            const cfg = sev(scan.overall_risk);
            return (
              <CardBox key={scan.id} cursor="pointer" onClick={() => navigate(`/admin/reports/${scan.id}`)}>
                <HStack justify="space-between">
                  <VStack align="start" spacing={0}>
                    <Text fontWeight="800" color={textColor}>{scan.target}</Text>
                    <Text fontSize="sm" color="gray.500">{scan.created_at ? new Date(scan.created_at).toLocaleDateString() : 'No date'}</Text>
                  </VStack>
                  <Badge colorScheme={cfg.scheme} borderRadius="full" px={3} fontSize="xs" fontWeight="700">{scan.overall_risk || 'None'}</Badge>
                </HStack>
              </CardBox>
            );
          })}
        </SimpleGrid>
      </Box>
    );
  }

  if (loading) return <LoadingState />;
  if (error) return <Alert status="error" borderRadius="16px" fontSize="sm" mt="130px"><AlertIcon />{error}</Alert>;
  if (!report) return <Alert status="warning" borderRadius="16px" fontSize="sm" mt="130px"><AlertIcon />Report is not ready yet.</Alert>;

  const cfg = sev(report.overall_risk);
  const createdAt = status?.created_at ? new Date(status.created_at) : null;
  const completedAt = status?.completed_at ? new Date(status.completed_at) : null;
  const duration = createdAt && completedAt ? Math.max(0, Math.round((completedAt - createdAt) / 1000)) : 0;

  return (
    <Box pt={{ base: '130px', md: '80px', xl: '80px' }}>
      <CardBox mb={6}>
        <HStack justify="space-between" flexWrap="wrap" gap={4}>
          <Box>
            <Badge colorScheme={cfg.scheme} borderRadius="full" mb={2} px={3} fontSize="xs" fontWeight="700">{report.overall_risk || 'None'}</Badge>
            <Heading size="lg" fontWeight="800" letterSpacing="-0.03em">{report.target}</Heading>
            <HStack spacing={4} mt={2} flexWrap="wrap">
              <Text fontSize="sm" color="gray.500">{report.mode}</Text>
              <Text fontSize="sm" color="gray.500">{createdAt ? createdAt.toLocaleString() : 'No date'}</Text>
              <Text fontSize="sm" color="gray.500">{duration}s</Text>
            </HStack>
          </Box>
          <RiskGauge score={Number(report.composite_score || 0)} label="Overall risk" />
        </HStack>
      </CardBox>

      <SimpleGrid columns={{ base: 2, md: 4 }} spacing={4} mb={6}>
        <Stat label="Total" value={report.total_findings} />
        <Stat label="Critical" value={report.critical_count} accent="red.500" />
        <Stat label="High" value={report.high_count} accent="orange.400" />
        <Stat label="Medium" value={report.medium_count} accent="yellow.500" />
      </SimpleGrid>

      <Box mb={6}>
        <HStack justify="space-between" mb={3}>
          <Heading size="sm" fontWeight="700">AI Analysis</Heading>
          <Button
            colorScheme="brand"
            size="sm"
            borderRadius="12px"
            fontWeight="700"
            leftIcon={<BrainIcon />}
            isLoading={aiLoading}
            isDisabled={aiStatus !== 'ready'}
            onClick={runAIAnalysis}
          >
            Run Analysis
          </Button>
        </HStack>
        <AIAnalysisPanel aiAnalysis={aiAnalysis} isLoading={aiLoading} />
      </Box>

      <Heading size="sm" fontWeight="700" mb={4}>Vulnerabilities</Heading>
      <CardBox>
        {(report.findings || []).length === 0 ? <EmptyState heading="No vulnerabilities" subtext="This report has no findings." /> : (
          <Accordion allowMultiple>
            {(report.findings || []).sort((a, b) => Number(b.risk_score || 0) - Number(a.risk_score || 0)).map((finding) => {
              const findingCfg = sev(finding.severity);
              const risk = Number(finding.risk_score || 0);
              return (
                <AccordionItem key={finding.id} border="none" borderBottom="1px solid" borderColor={accordionBorder}>
                  <h2>
                    <AccordionButton py={4}>
                      <HStack w="full" justify="space-between" align="center">
                        <HStack spacing={3} minW={0}>
                          <Box w="4px" h="40px" borderRadius="full" bg={findingCfg.border} flexShrink={0} />
                          <VStack align="start" spacing={0} minW={0}>
                            <HStack spacing={2}>
                              <Text fontWeight="700" fontSize="sm" color={textColor} noOfLines={1}>{finding.service || 'Unknown service'}</Text>
                              {finding.port ? <Badge colorScheme="gray" fontSize="xs" borderRadius="full" px={3}>:{finding.port}</Badge> : null}
                            </HStack>
                            {finding.cve_id ? (
                              <CVETooltip cve_id={finding.cve_id} finding={finding}>
                                <Text fontSize="xs" color="brand.400" fontWeight="600" cursor="pointer" borderBottom="1px dashed" borderColor="brand.300" display="inline">
                                  {finding.cve_id}
                                </Text>
                              </CVETooltip>
                            ) : null}
                          </VStack>
                        </HStack>
                        <HStack spacing={3}>
                          <Badge colorScheme={findingCfg.scheme} borderRadius="full" px={3} fontSize="xs" fontWeight="700">{finding.severity}</Badge>
                          {finding.actively_exploited ? <Badge colorScheme="red" borderRadius="full" px={3} fontSize="xs" fontWeight="700">Exploited</Badge> : null}
                          <Text fontSize="sm" fontWeight="700">{risk}</Text>
                          <AccordionIcon />
                        </HStack>
                      </HStack>
                    </AccordionButton>
                  </h2>
                  <AccordionPanel bg={panelBg} p={5}>
                    <SimpleGrid columns={{ base: 1, md: 2 }} spacing={5}>
                      <VStack align="stretch" spacing={4}>
                        <Box>
                          <Label>CVE ID</Label>
                          {finding.cve_id ? (
                            <CVETooltip cve_id={finding.cve_id} finding={finding}>
                              <Text fontSize="sm" color="brand.400" fontWeight="700" cursor="pointer" borderBottom="1px dashed" borderColor="brand.300" display="inline">{finding.cve_id}</Text>
                            </CVETooltip>
                          ) : <Text fontSize="sm" color="gray.400">Not assigned</Text>}
                        </Box>
                        <Box>
                          <Label>CVSS Score</Label>
                          <HStack>
                            <Text fontSize="sm" fontWeight="800" color={scoreColor(Number(finding.cvss_score || 0) * 10)}>{finding.cvss_score ?? 'N/A'}</Text>
                            <Box flex={1} bg={trackBg} h="6px" borderRadius="full" overflow="hidden">
                              <Box h="6px" bg={scoreColor(Number(finding.cvss_score || 0) * 10)} w={`${Number(finding.cvss_score || 0) * 10}%`} />
                            </Box>
                          </HStack>
                        </Box>
                        <Box>
                          <Label>Description</Label>
                          <Text fontSize="sm" color={mutedText} lineHeight="1.6">{finding.description || 'No description available.'}</Text>
                        </Box>
                      </VStack>
                      <VStack align="stretch" spacing={4}>
                        <Box bg={remediationBg} borderRadius="16px" p={4}>
                          <Label>Remediation</Label>
                          <Text fontSize="sm" color={mutedText} lineHeight="1.6">{finding.remediation || 'No remediation provided.'}</Text>
                        </Box>
                        {finding.patch_url ? <Box><Label>Patch</Label><Link color="brand.400" fontWeight="700" fontSize="sm" href={finding.patch_url} isExternal>{finding.patch_url}</Link></Box> : null}
                        <Box><Label>Source</Label><Badge colorScheme="gray" borderRadius="full" px={3} fontSize="xs" fontWeight="700">{finding.scanner_source || 'unknown'}</Badge></Box>
                      </VStack>
                    </SimpleGrid>
                    <HStack mt={5}>
                      <Button size="sm" variant="outline" colorScheme="brand" borderRadius="12px" fontWeight="700" onClick={() => askAI(finding)}>
                        Ask AI about this
                      </Button>
                    </HStack>
                  </AccordionPanel>
                </AccordionItem>
              );
            })}
          </Accordion>
        )}
      </CardBox>
    </Box>
  );
}
