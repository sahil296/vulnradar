import React, { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  AlertIcon,
  Badge,
  Box,
  Button,
  Flex,
  HStack,
  Heading,
  SimpleGrid,
  Spinner,
  Table,
  TableContainer,
  Tbody,
  Td,
  Text,
  Th,
  Thead,
  Tr,
  VStack,
  useColorMode,
  useColorModeValue,
} from '@chakra-ui/react';
import { useNavigate } from 'react-router-dom';
import AgentConsole from 'components/vulnradar/AgentConsole';
import AIAnalysisPanel from 'components/vulnradar/AIAnalysisPanel';
import CVETooltip from 'components/vulnradar/CVETooltip';
import API_BASE from 'api/config';
import { getScanReport, listScans } from 'api/vulnradar';

const SEV = {
  CRITICAL: { scheme: 'red', border: 'red.500', light: 'red.50', dark: 'red.900' },
  HIGH: { scheme: 'orange', border: 'orange.400', light: 'orange.50', dark: 'orange.900' },
  MEDIUM: { scheme: 'yellow', border: 'yellow.500', light: 'yellow.50', dark: 'yellow.900' },
  LOW: { scheme: 'green', border: 'green.500', light: 'green.50', dark: 'green.900' },
  INFO: { scheme: 'blue', border: 'blue.400', light: 'blue.50', dark: 'blue.900' },
};
const sev = (s) => SEV[String(s || '').toUpperCase()] || SEV.INFO;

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
          <path d="M4 19V5M4 19h16M8 16v-5M12 16V8M16 16v-3" />
        </svg>
      </Box>
      <Text fontWeight="700" color="gray.500">{heading}</Text>
      <Text fontSize="sm" color="gray.400">{subtext}</Text>
    </Flex>
  );
}

function StatIcon({ type }) {
  if (type === 'critical') {
    return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="22" height="22"><path d="M12 3l10 18H2L12 3z" /><path d="M12 9v5M12 17h.01" /></svg>;
  }
  if (type === 'score') {
    return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="22" height="22"><path d="M4 14a8 8 0 0 1 16 0" /><path d="M12 14l4-4" /><path d="M7 18h10" /></svg>;
  }
  if (type === 'target') {
    return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="22" height="22"><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18" /></svg>;
  }
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="22" height="22"><circle cx="12" cy="12" r="8" /><circle cx="12" cy="12" r="3" /><path d="M12 12l6-4" /></svg>;
}

function StatCard({ label, value, type, color, bg }) {
  const textColor = useColorModeValue('gray.800', 'white');
  return (
    <CardBox>
      <HStack spacing={4}>
        <Box w="52px" h="52px" borderRadius="16px" bg={bg} color={color} display="flex" alignItems="center" justifyContent="center">
          <StatIcon type={type} />
        </Box>
        <VStack align="start" spacing={0}>
          <Text fontSize="2xl" fontWeight="800" color={textColor}>{value}</Text>
          <Text fontSize="xs" color="gray.500" fontWeight="600" textTransform="uppercase" letterSpacing="0.06em">{label}</Text>
        </VStack>
      </HStack>
    </CardBox>
  );
}

function SeverityBreakdown({ counts }) {
  const total = counts.reduce((sum, item) => sum + item.count, 0);
  const trackBg = useColorModeValue('gray.100', 'navy.600');
  return (
    <CardBox>
      <Heading size="md" fontWeight="700" letterSpacing="-0.01em" mb={5}>Findings by Severity</Heading>
      <VStack spacing={3} align="stretch">
        {counts.map((item) => (
          <HStack key={item.name}>
            <Text fontSize="xs" fontWeight="600" w="60px" color={item.color}>{item.name}</Text>
            <Box flex={1} bg={trackBg} borderRadius="full" h="10px" overflow="hidden">
              <Box h="10px" borderRadius="full" bg={item.color} w={`${total > 0 ? (item.count / total) * 100 : 0}%`} transition="width 0.8s cubic-bezier(0.4,0,0.2,1)" />
            </Box>
            <Text fontSize="xs" fontWeight="700" w="28px" textAlign="right">{item.count}</Text>
          </HStack>
        ))}
      </VStack>
    </CardBox>
  );
}

function RiskTrend({ scans }) {
  const { colorMode } = useColorMode();
  const svgW = 400;
  const svgH = 130;
  const pad = 24;
  const pts = scans.slice(0, 10).reverse().map((scan, index, arr) => {
    const score = Number(scan.composite_score || 0);
    return {
      score,
      x: pad + (index / Math.max(arr.length - 1, 1)) * (svgW - pad * 2),
      y: svgH - pad - (score / 100) * (svgH - pad * 2),
    };
  });
  const area = pts.length ? `M${pts[0].x},${svgH - pad} ${pts.map((p) => `L${p.x},${p.y}`).join(' ')} L${pts[pts.length - 1].x},${svgH - pad} Z` : '';
  const last = pts[pts.length - 1]?.score || 0;
  const prev = pts[pts.length - 2]?.score || 0;
  const trend = last > prev ? 'rising' : last < prev ? 'falling' : 'stable';

  return (
    <CardBox>
      <Heading size="md" fontWeight="700" letterSpacing="-0.01em" mb={5}>Risk Score Trend</Heading>
      {pts.length === 0 ? <EmptyState heading="No trend data" subtext="Run scans to build a risk trend." /> : (
        <>
          <Box color={colorMode === 'dark' ? 'navy.600' : 'gray.100'}>
            <svg viewBox={`0 0 ${svgW} ${svgH}`} style={{ width: '100%' }}>
              <defs>
                <linearGradient id="trendGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--chakra-colors-brand-400)" stopOpacity="0.3" />
                  <stop offset="100%" stopColor="var(--chakra-colors-brand-400)" stopOpacity="0" />
                </linearGradient>
              </defs>
              <path d={area} fill="url(#trendGrad)" />
              {[25, 50, 75].map((value) => (
                <line key={value} x1={pad} x2={svgW - pad} y1={svgH - pad - (value / 100) * (svgH - pad * 2)} y2={svgH - pad - (value / 100) * (svgH - pad * 2)} stroke="currentColor" strokeWidth="1" strokeDasharray="4 4" />
              ))}
              <polyline fill="none" stroke="var(--chakra-colors-brand-400)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" points={pts.map((p) => `${p.x},${p.y}`).join(' ')} />
              {pts.map((p, index) => (
                <circle key={index} cx={p.x} cy={p.y} r="4" fill={p.score >= 80 ? 'var(--chakra-colors-red-400)' : p.score >= 60 ? 'var(--chakra-colors-orange-300)' : 'var(--chakra-colors-green-300)'} stroke="white" strokeWidth="2" />
              ))}
            </svg>
          </Box>
          <HStack justify="space-between">
            <Text fontSize="xs" color="gray.500">Last score: {last}</Text>
            <Text fontSize="xs" color="gray.400">Trend: {trend}</Text>
          </HStack>
        </>
      )}
    </CardBox>
  );
}

function statusColor(status) {
  if (status === 'completed') return 'green';
  if (status === 'running') return 'teal';
  if (status === 'failed') return 'red';
  return 'gray';
}

export default function SecurityOverview() {
  const [scans, setScans] = useState([]);
  const [latestFindings, setLatestFindings] = useState([]);
  const [aiStatus, setAiStatus] = useState('unavailable');
  const [aiAnalysis, setAiAnalysis] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const navigate = useNavigate();
  const tableHeadBg = useColorModeValue('gray.50', 'navy.900');
  const textColor = useColorModeValue('gray.800', 'white');
  const vulnCardBg = useColorModeValue('white', 'navy.800');

  useEffect(() => {
    (async () => {
      try {
        setLoading(true);
        const scanList = await listScans();
        setScans(scanList);
        if (scanList[0]?.id) {
          const report = await getScanReport(scanList[0].id).catch(() => null);
          setLatestFindings(report?.findings || []);
        }
        const statusResponse = await fetch(`${API_BASE}/ai/status`).then((r) => r.json()).catch(() => ({ status: 'unavailable' }));
        setAiStatus(statusResponse.status || 'unavailable');
      } catch (err) {
        setError(err.message || 'Unable to load dashboard');
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const metrics = useMemo(() => {
    const totalScans = scans.length;
    const criticalCount = latestFindings.filter((f) => f.severity === 'CRITICAL').length;
    const highCount = latestFindings.filter((f) => f.severity === 'HIGH').length;
    const medCount = latestFindings.filter((f) => f.severity === 'MEDIUM').length;
    const lowCount = latestFindings.filter((f) => f.severity === 'LOW').length;
    return {
      totalScans,
      criticalCount,
      highCount,
      medCount,
      lowCount,
      lastScore: scans[0]?.composite_score || 0,
      uniqueTargets: new Set(scans.map((scan) => scan.target)).size,
      severityCounts: [
        { name: 'Critical', count: criticalCount, color: 'red.500' },
        { name: 'High', count: highCount, color: 'orange.400' },
        { name: 'Medium', count: medCount, color: 'yellow.500' },
        { name: 'Low', count: lowCount, color: 'green.500' },
      ],
    };
  }, [latestFindings, scans]);

  const runAIAnalysis = async () => {
    if (!scans[0]?.id || aiStatus !== 'ready') return;
    setAiLoading(true);
    try {
      const response = await fetch(`${API_BASE}/ai/analyze/${scans[0].id}`, { method: 'POST' });
      setAiAnalysis(await response.json());
    } catch {
      setAiAnalysis({ summary: 'AI service temporarily unavailable.', attack_chains: [], priority_fixes: [] });
    } finally {
      setAiLoading(false);
    }
  };

  if (loading) return <LoadingState />;
  if (error) return <Alert status="error" borderRadius="16px" fontSize="sm"><AlertIcon />{error}</Alert>;

  const latestScanId = scans[0]?.id;
  const topFindings = [...latestFindings].sort((a, b) => Number(b.risk_score || 0) - Number(a.risk_score || 0)).slice(0, 8);

  return (
    <Box pt={{ base: '130px', md: '80px', xl: '80px' }}>
      <Box mb={6}>
        <Heading size="lg" fontWeight="800" letterSpacing="-0.03em">Dashboard</Heading>
        <Text fontSize="sm" color="gray.500" mt={1}>Security overview and vulnerability intelligence</Text>
      </Box>

      <SimpleGrid columns={{ base: 2, lg: 4 }} spacing={5} mb={6}>
        <StatCard label="Total Scans" value={metrics.totalScans} type="total" color="brand.400" bg="brand.50" />
        <StatCard label="Critical" value={metrics.criticalCount} type="critical" color="red.500" bg="red.50" />
        <StatCard label="Risk Score" value={metrics.lastScore} type="score" color="orange.400" bg="orange.50" />
        <StatCard label="Targets" value={metrics.uniqueTargets} type="target" color="green.500" bg="green.50" />
      </SimpleGrid>

      <SimpleGrid columns={{ base: 1, lg: 2 }} spacing={5} mb={6}>
        <SeverityBreakdown counts={metrics.severityCounts} />
        <RiskTrend scans={scans} />
      </SimpleGrid>

      <Box mb={6}>
        <AgentConsole aiStatus={aiStatus} />
      </Box>

      <Box mb={6}>
        <Heading size="md" fontWeight="700" letterSpacing="-0.01em">Latest Vulnerabilities</Heading>
        <Text fontSize="sm" color="gray.500" mt={1}>From most recent scan. Hover any CVE for AI details.</Text>
      </Box>
      {topFindings.length === 0 ? <CardBox mb={6}><EmptyState heading="No vulnerabilities yet" subtext="Launch a scan to populate vulnerability intelligence." /></CardBox> : (
        <SimpleGrid columns={{ base: 1, md: 2, xl: 4 }} spacing={4} mb={6}>
          {topFindings.map((finding) => {
            const cfg = sev(finding.severity);
            return (
              <Box
                key={finding.id}
                bg={vulnCardBg}
                borderRadius="16px"
                p={4}
                borderTop="3px solid"
                borderColor={cfg.border}
                shadow="sm"
                transition="all 0.2s ease"
                _hover={{ shadow: 'xl', transform: 'translateY(-3px)' }}
                cursor="pointer"
                onClick={() => latestScanId && navigate(`/admin/reports/${latestScanId}`)}
              >
                <HStack justify="space-between" mb={3}>
                  <Badge colorScheme={cfg.scheme} borderRadius="full" fontSize="xs" fontWeight="700" px={3}>
                    {finding.severity}
                  </Badge>
                  <Text fontSize="xs" fontWeight="800" color={Number(finding.risk_score || 0) >= 80 ? 'red.500' : Number(finding.risk_score || 0) >= 60 ? 'orange.400' : Number(finding.risk_score || 0) >= 40 ? 'yellow.500' : 'green.500'}>
                    {finding.risk_score}/100
                  </Text>
                </HStack>
                <Text fontSize="sm" fontWeight="700" color={textColor} mb={1} noOfLines={1}>
                  {finding.service}{finding.port ? ` :${finding.port}` : ''}
                </Text>
                {finding.cve_id ? (
                  <CVETooltip cve_id={finding.cve_id} finding={finding}>
                    <Text fontSize="xs" color="brand.400" fontWeight="600" cursor="pointer" display="inline-block" mb={2} borderBottom="1px dashed" borderColor="brand.300">
                      {finding.cve_id}
                    </Text>
                  </CVETooltip>
                ) : null}
                <Text fontSize="xs" color="gray.500" noOfLines={2} lineHeight="1.5">{finding.description}</Text>
                {finding.actively_exploited ? <Badge colorScheme="red" borderRadius="full" fontSize="xs" mt={2} px={3} fontWeight="700">Actively Exploited</Badge> : null}
              </Box>
            );
          })}
        </SimpleGrid>
      )}

      <SimpleGrid columns={{ base: 1, lg: 2 }} spacing={5}>
        <CardBox>
          <Heading size="md" fontWeight="700" letterSpacing="-0.01em" mb={4}>Recent Scans</Heading>
          {scans.length === 0 ? <EmptyState heading="No scans found" subtext="Start a scan to build recent scan history." /> : (
            <TableContainer>
              <Table size="sm">
                <Thead bg={tableHeadBg}>
                  <Tr>
                    {['Target', 'Mode', 'Status', 'Risk', 'Findings', 'Date', 'Action'].map((head) => (
                      <Th key={head} fontSize="xs" textTransform="uppercase" letterSpacing="wider" color="gray.500">{head}</Th>
                    ))}
                  </Tr>
                </Thead>
                <Tbody>
                  {scans.slice(0, 8).map((scan) => {
                    const cfg = sev(scan.overall_risk);
                    return (
                      <Tr key={scan.id}>
                        <Td fontWeight="700">{scan.target}</Td>
                        <Td>{scan.mode}</Td>
                        <Td><Badge colorScheme={statusColor(scan.status)} borderRadius="full" fontSize="xs" px={3} fontWeight="700">{scan.status}</Badge></Td>
                        <Td><Badge colorScheme={cfg.scheme} borderRadius="full" fontSize="xs" px={3} fontWeight="700">{scan.overall_risk || 'None'}</Badge></Td>
                        <Td>{scan.findings_count || 0}</Td>
                        <Td>{scan.created_at ? new Date(scan.created_at).toLocaleDateString() : 'N/A'}</Td>
                        <Td><Button size="xs" colorScheme="brand" variant="ghost" borderRadius="16px" fontWeight="700" onClick={() => navigate(`/admin/reports/${scan.id}`)}>View</Button></Td>
                      </Tr>
                    );
                  })}
                </Tbody>
              </Table>
            </TableContainer>
          )}
        </CardBox>

        <CardBox>
          <HStack justify="space-between" mb={3}>
            <Heading size="md" fontWeight="700" letterSpacing="-0.01em">AI Insight</Heading>
            <Button colorScheme="brand" size="sm" borderRadius="12px" fontWeight="700" isLoading={aiLoading} isDisabled={aiStatus !== 'ready' || !scans[0]} onClick={runAIAnalysis}>
              Run AI Analysis
            </Button>
          </HStack>
          {aiStatus === 'loading' ? <Alert status="warning" borderRadius="16px" fontSize="sm" mb={4}><AlertIcon />Custom Agent model loading...</Alert> : null}
          {aiStatus === 'unavailable' ? <Alert status="error" borderRadius="16px" fontSize="sm" mb={4}><AlertIcon />Custom Agent model provider offline.</Alert> : null}
          <AIAnalysisPanel aiAnalysis={aiAnalysis} isLoading={aiLoading} />
        </CardBox>
      </SimpleGrid>
    </Box>
  );
}
