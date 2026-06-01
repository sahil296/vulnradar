import React, { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  AlertIcon,
  Badge,
  Box,
  Button,
  Drawer,
  DrawerBody,
  DrawerCloseButton,
  DrawerContent,
  DrawerHeader,
  DrawerOverlay,
  Flex,
  HStack,
  Heading,
  Input,
  Link,
  Select,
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
  useColorModeValue,
  useDisclosure,
  useToast,
} from '@chakra-ui/react';
import CVETooltip from 'components/vulnradar/CVETooltip';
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
  const iconBg = useColorModeValue('gray.100', 'navy.700');
  return (
    <Flex direction="column" align="center" justify="center" py={20} gap={3}>
      <Box w="64px" h="64px" borderRadius="20px" bg={iconBg} display="flex" alignItems="center" justifyContent="center" color="gray.400">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="28" height="28">
          <path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01" />
        </svg>
      </Box>
      <Text fontWeight="700" color="gray.500">{heading}</Text>
      <Text fontSize="sm" color="gray.400">{subtext}</Text>
    </Flex>
  );
}

function scoreColor(score) {
  if (score >= 80) return 'red.500';
  if (score >= 60) return 'orange.400';
  if (score >= 40) return 'yellow.500';
  return 'green.500';
}

function Label({ children }) {
  return (
    <Text fontSize="xs" fontWeight="600" letterSpacing="0.08em" textTransform="uppercase" color="gray.500" mb={1}>
      {children}
    </Text>
  );
}

export default function Findings() {
  const [scans, setScans] = useState([]);
  const [selectedScanId, setSelectedScanId] = useState('');
  const [findings, setFindings] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [selectedFinding, setSelectedFinding] = useState(null);
  const toast = useToast();
  const { isOpen, onOpen, onClose } = useDisclosure();
  const headBg = useColorModeValue('gray.50', 'navy.900');
  const rowHover = useColorModeValue('gray.50', 'navy.700');
  const textColor = useColorModeValue('gray.800', 'white');
  const mutedText = useColorModeValue('gray.600', 'gray.300');
  const trackBg = useColorModeValue('gray.100', 'navy.600');
  const remediationBg = useColorModeValue('green.50', 'green.900');

  useEffect(() => {
    (async () => {
      try {
        const data = await listScans();
        setScans(data);
        setSelectedScanId(data.find((scan) => scan.status === 'completed')?.id || data[0]?.id || '');
      } catch (err) {
        setError(err.message);
        toast({ title: 'Unable to load scans', description: err.message, status: 'error' });
      }
    })();
  }, [toast]);

  useEffect(() => {
    if (!selectedScanId) return undefined;
    (async () => {
      try {
        setLoading(true);
        setError('');
        const report = await getScanReport(selectedScanId);
        setFindings(report.findings || []);
      } catch (err) {
        setFindings([]);
        setError(err.message);
      } finally {
        setLoading(false);
      }
    })();
    return undefined;
  }, [selectedScanId]);

  const filtered = useMemo(() => findings.filter((finding) => {
    const haystack = [finding.cve_id, finding.service, finding.port, finding.description].join(' ').toLowerCase();
    const matchesSearch = !searchQuery || haystack.includes(searchQuery.toLowerCase());
    const matchesSeverity = severityFilter === 'ALL' || String(finding.severity || '').toUpperCase() === severityFilter;
    return matchesSearch && matchesSeverity;
  }), [findings, searchQuery, severityFilter]);

  const openDetails = (finding) => {
    setSelectedFinding(finding);
    onOpen();
  };

  const askAI = (finding) => {
    window.dispatchEvent(new CustomEvent('vulnradar-ai-prefill', {
      detail: { message: `Explain ${finding.cve_id || finding.service} and how to fix it` },
    }));
  };

  return (
    <Box pt={{ base: '130px', md: '80px', xl: '80px' }}>
      <Box mb={6}>
        <Heading size="lg" fontWeight="800" letterSpacing="-0.03em">Findings</Heading>
        <Text fontSize="sm" color="gray.500" mt={1}>All vulnerabilities from your scans</Text>
      </Box>

      <HStack flexWrap="wrap" gap={3} mb={5}>
        <Select
          maxW="280px"
          borderRadius="16px"
          focusBorderColor="brand.400"
          _focus={{ boxShadow: '0 0 0 1px var(--chakra-colors-brand-400)' }}
          value={selectedScanId}
          onChange={(event) => setSelectedScanId(event.target.value)}
        >
          <option value="">Select scan</option>
          {scans.map((scan) => (
            <option key={scan.id} value={scan.id}>{scan.target} - {scan.created_at ? new Date(scan.created_at).toLocaleDateString() : 'No date'}</option>
          ))}
        </Select>
        <Input
          maxW="220px"
          borderRadius="16px"
          focusBorderColor="brand.400"
          _focus={{ boxShadow: '0 0 0 1px var(--chakra-colors-brand-400)' }}
          value={searchQuery}
          onChange={(event) => setSearchQuery(event.target.value)}
          placeholder="Search CVE, service, description"
        />
        {['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((filter) => {
          const active = severityFilter === filter;
          const cfg = filter === 'ALL' ? { scheme: 'gray' } : sev(filter);
          return (
            <Button
              key={filter}
              size="sm"
              variant={active ? 'solid' : 'ghost'}
              colorScheme={active ? cfg.scheme : 'gray'}
              borderRadius="16px"
              fontWeight="700"
              onClick={() => setSeverityFilter(filter)}
            >
              {filter === 'ALL' ? 'All' : filter[0] + filter.slice(1).toLowerCase()}
            </Button>
          );
        })}
        <Text ml={{ base: 0, lg: 'auto' }} fontSize="xs" color="gray.500">
          {filtered.length} of {findings.length} findings
        </Text>
      </HStack>

      {error ? <Alert status="error" borderRadius="16px" fontSize="sm" mb={5}><AlertIcon />{error}</Alert> : null}

      <CardBox overflow="hidden">
        {loading ? <LoadingState /> : !selectedScanId ? <EmptyState heading="No scan selected" subtext="Select a scan to review findings." /> : filtered.length === 0 ? <EmptyState heading="No findings found" subtext="Adjust filters or run another scan." /> : (
          <TableContainer>
            <Table size="sm">
              <Thead bg={headBg}>
                <Tr>
                  {['Severity', 'Service/Port', 'CVE ID', 'CVSS', 'Risk Score', 'Exploited', 'Actions'].map((head) => (
                    <Th key={head} fontSize="xs" textTransform="uppercase" letterSpacing="wider" color="gray.500">{head}</Th>
                  ))}
                </Tr>
              </Thead>
              <Tbody>
                {filtered.sort((a, b) => Number(b.risk_score || 0) - Number(a.risk_score || 0)).map((finding) => {
                  const cfg = sev(finding.severity);
                  const score = Number(finding.risk_score || 0);
                  return (
                    <Tr key={finding.id} _hover={{ bg: rowHover }} transition="background 0.15s" borderLeft="3px solid" borderColor={cfg.border}>
                      <Td><Badge colorScheme={cfg.scheme} borderRadius="full" px={3} fontSize="xs" fontWeight="700">{finding.severity || 'INFO'}</Badge></Td>
                      <Td>
                        <Text fontWeight="600" color={textColor}>{finding.service || 'Unknown'}</Text>
                        <Text fontSize="xs" color="gray.500">{finding.port ? `Port ${finding.port}` : 'No port'}</Text>
                      </Td>
                      <Td>
                        {finding.cve_id ? (
                          <CVETooltip cve_id={finding.cve_id} finding={finding}>
                            <Text fontSize="sm" fontWeight="600" color="brand.400" cursor="pointer" borderBottom="1px dashed" borderColor="brand.300" display="inline">
                              {finding.cve_id}
                            </Text>
                          </CVETooltip>
                        ) : <Text color="gray.400">-</Text>}
                      </Td>
                      <Td><Text fontSize="sm" fontWeight="700" color={scoreColor(Number(finding.cvss_score || 0) * 10)}>{finding.cvss_score ?? '-'}</Text></Td>
                      <Td>
                        <HStack>
                          <Box w="60px" bg={trackBg} borderRadius="full" h="6px" overflow="hidden">
                            <Box h="6px" borderRadius="full" bg={scoreColor(score)} w={`${score}%`} />
                          </Box>
                          <Text fontSize="xs" fontWeight="700">{score}</Text>
                        </HStack>
                      </Td>
                      <Td>{finding.actively_exploited ? <Badge colorScheme="red" borderRadius="full" px={3} fontSize="xs" fontWeight="700">Yes</Badge> : <Text color="gray.400">-</Text>}</Td>
                      <Td><Button size="xs" variant="ghost" colorScheme="brand" borderRadius="16px" fontWeight="700" onClick={() => openDetails(finding)}>Details</Button></Td>
                    </Tr>
                  );
                })}
              </Tbody>
            </Table>
          </TableContainer>
        )}
      </CardBox>

      <Drawer isOpen={isOpen} placement="right" onClose={onClose} size="md">
        <DrawerOverlay />
        <DrawerContent maxW="420px">
          <DrawerCloseButton />
          <DrawerHeader>
            <VStack align="start" spacing={2}>
              <Text fontWeight="800" color={textColor}>{selectedFinding?.service || 'Finding details'}</Text>
              {selectedFinding ? <Badge colorScheme={sev(selectedFinding.severity).scheme} borderRadius="full" px={3} fontSize="xs" fontWeight="700">{selectedFinding.severity}</Badge> : null}
            </VStack>
          </DrawerHeader>
          <DrawerBody>
            {selectedFinding ? (
              <VStack spacing={5} align="stretch">
                {selectedFinding.cve_id ? (
                  <Box>
                    <Label>CVE ID</Label>
                    <CVETooltip cve_id={selectedFinding.cve_id} finding={selectedFinding}>
                      <Text fontSize="sm" fontWeight="700" color="brand.400" cursor="pointer" borderBottom="1px dashed" borderColor="brand.300" display="inline">
                        {selectedFinding.cve_id}
                      </Text>
                    </CVETooltip>
                  </Box>
                ) : null}
                <Box>
                  <Label>Description</Label>
                  <Text fontSize="sm" color={mutedText} lineHeight="1.6">{selectedFinding.description || 'No description available.'}</Text>
                </Box>
                <Box bg={remediationBg} borderRadius="16px" p={4}>
                  <Label>Remediation</Label>
                  <Text fontSize="sm" color={mutedText} lineHeight="1.6">{selectedFinding.remediation || 'No remediation provided.'}</Text>
                </Box>
                {selectedFinding.patch_url ? <Link color="brand.400" fontWeight="700" fontSize="sm" href={selectedFinding.patch_url} isExternal>Patch reference</Link> : null}
                {selectedFinding.exploit_url ? <Link color="red.400" fontWeight="700" fontSize="sm" href={selectedFinding.exploit_url} isExternal>Exploit reference</Link> : null}
                <Button colorScheme="brand" borderRadius="16px" fontWeight="700" onClick={() => askAI(selectedFinding)}>Ask AI</Button>
              </VStack>
            ) : null}
          </DrawerBody>
        </DrawerContent>
      </Drawer>
    </Box>
  );
}
