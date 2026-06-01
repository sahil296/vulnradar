import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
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
  Input,
  Link,
  Select,
  SimpleGrid,
  Spinner,
  Stat,
  StatLabel,
  StatNumber,
  Tab,
  TabList,
  TabPanel,
  TabPanels,
  Tabs,
  Text,
  Textarea,
  VStack,
  useColorModeValue,
  useToast,
} from '@chakra-ui/react';
import {
  MdAttachFile,
  MdCancel,
  MdCheckCircle,
  MdSearch,
  MdSend,
  MdTerminal,
} from 'react-icons/md';

import {
  approveAgentAction,
  createAgentSession,
  createAgentTerminalSocket,
  getAgentDashboard,
  getRuntimeCapabilities,
  lookupCve,
  publicMetadataLookup,
  rejectAgentAction,
  safeOsintLookup,
  saveAgentScope,
  sendAgentMessageWithContext,
  uploadFileArtifact,
} from 'api/vulnradar';
import { useUserPreferences } from 'contexts/UserPreferencesContext';

const splitLines = (value) => value.split('\n').map((item) => item.trim()).filter(Boolean);
const actionNeedsApproval = (action) => ['pending', 'proposed'].includes(action?.status);

function CardBox({ children, ...props }) {
  const bg = useColorModeValue('white', 'navy.800');
  const border = useColorModeValue('gray.100', 'whiteAlpha.100');
  return (
    <Box bg={bg} border="1px solid" borderColor={border} borderRadius="22px" shadow="14px 17px 40px 4px rgba(112,144,176,0.08)" p={5} {...props}>
      {children}
    </Box>
  );
}

function MessageBubble({ message, operatorName, agentName }) {
  const isUser = message.role === 'user';
  const userBg = useColorModeValue('brand.50', 'whiteAlpha.100');
  const agentBg = useColorModeValue('gray.50', 'whiteAlpha.50');
  const muted = useColorModeValue('gray.500', 'gray.400');
  return (
    <Flex justify={isUser ? 'flex-end' : 'flex-start'}>
      <Box maxW={{ base: '92%', md: '78%' }} bg={isUser ? userBg : agentBg} borderRadius="18px" p={4}>
        <Text fontSize="xs" fontWeight="800" color={muted} mb={2}>
          {isUser ? operatorName : agentName}
        </Text>
        <Text fontSize="sm" whiteSpace="pre-wrap" lineHeight="1.7">{message.content}</Text>
      </Box>
    </Flex>
  );
}

function RuntimeCard({ runtime, selected, onSelect }) {
  const available = Boolean(runtime.available);
  return (
    <Box
      p={4}
      border="1px solid"
      borderColor={selected ? 'brand.400' : 'whiteAlpha.200'}
      borderRadius="18px"
      opacity={available ? 1 : 0.55}
      bg={selected ? 'whiteAlpha.100' : 'transparent'}
    >
      <HStack justify="space-between" mb={2}>
        <Text fontWeight="900">{runtime.label}</Text>
        <Badge colorScheme={available ? 'green' : 'gray'}>{available ? 'Available' : runtime.phase}</Badge>
      </HStack>
      <Text fontSize="sm" color="gray.500" minH="42px">{runtime.message}</Text>
      <Button mt={3} size="sm" w="100%" borderRadius="14px" isDisabled={!available} onClick={() => onSelect(runtime.key)}>
        {available ? 'Use Runtime' : 'Coming in Phase 3'}
      </Button>
    </Box>
  );
}

export default function AgentWorkspace() {
  const { identity } = useUserPreferences();
  const operatorName = identity.operatorName || 'Operator';
  const agentName = identity.agentName || 'VulnRadar AI';
  const [dashboard, setDashboard] = useState(null);
  const [session, setSession] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [scopeName, setScopeName] = useState('Enterprise Scope Profile');
  const [inScope, setInScope] = useState('');
  const [exclusions, setExclusions] = useState('');
  const [strategy, setStrategy] = useState('standard');
  const [vector, setVector] = useState('web');
  const [targetUri, setTargetUri] = useState('');
  const [fileArtifacts, setFileArtifacts] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [capabilities, setCapabilities] = useState([]);
  const [runtime, setRuntime] = useState('linux');
  const [terminalOutput, setTerminalOutput] = useState('');
  const [terminalInput, setTerminalInput] = useState('');
  const [terminalConnected, setTerminalConnected] = useState(false);
  const [intelQuery, setIntelQuery] = useState('');
  const [intelMode, setIntelMode] = useState('safe_osint');
  const [intelResults, setIntelResults] = useState([]);
  const [intelLoading, setIntelLoading] = useState(false);
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);
  const terminalSocket = useRef(null);
  const toast = useToast();
  const muted = useColorModeValue('gray.500', 'gray.400');
  const pageBg = useColorModeValue('gray.50', '#050B14');
  const terminalBg = useColorModeValue('gray.900', 'black');
  const actions = useMemo(() => dashboard?.actions || [], [dashboard]);
  const pendingActions = useMemo(() => actions.filter(actionNeedsApproval), [actions]);
  const jobs = dashboard?.jobs || [];
  const artifacts = dashboard?.artifacts || [];
  const availableRuntimeKeys = useMemo(() => new Set(capabilities.filter((item) => item.available).map((item) => item.key)), [capabilities]);

  const loadDashboard = useCallback(async () => {
    const data = await getAgentDashboard();
    setDashboard(data);
    if (data.active_scope) {
      setScopeName(data.active_scope.name || 'Enterprise Scope Profile');
      setInScope((data.active_scope.in_scope || []).join('\n'));
      setExclusions((data.active_scope.exclusions || []).join('\n'));
    }
    const activeSession = data.sessions?.[0] || null;
    setSession((current) => current || activeSession);
    return data;
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const [dashboardData, capabilityData] = await Promise.all([
          loadDashboard(),
          getRuntimeCapabilities(),
        ]);
        setCapabilities(capabilityData.runtimes || []);
        if (!dashboardData.sessions?.length) {
          const created = await createAgentSession(`${operatorName} Defensive Session`);
          setSession(created);
          setMessages(created.messages || []);
          await loadDashboard();
        }
      } catch (error) {
        toast({ title: 'Agent workspace unavailable', description: error.message, status: 'error' });
      } finally {
        setLoading(false);
      }
    })();
    return () => terminalSocket.current?.close();
  }, [loadDashboard, operatorName, toast]);

  useEffect(() => {
    setMessages(session?.messages || []);
  }, [session]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, busy]);

  const currentSession = async () => {
    if (session) return session;
    const created = await createAgentSession(`${operatorName} Defensive Session`);
    setSession(created);
    await loadDashboard();
    return created;
  };

  const saveScope = async () => {
    try {
      const saved = await saveAgentScope({
        session_id: session?.id || null,
        name: scopeName,
        in_scope: splitLines(inScope),
        exclusions: splitLines(exclusions),
        allowed_validation_depth: 'proof-only',
      });
      setDashboard((current) => ({ ...(current || {}), active_scope: saved }));
      toast({ title: 'Scope saved', status: 'success' });
    } catch (error) {
      toast({ title: 'Scope save failed', description: error.message, status: 'error' });
    }
  };

  const sendMessage = async (override) => {
    const outgoing = (override || input).trim();
    if (!outgoing || busy) return;
    setBusy(true);
    setInput('');
    setMessages((current) => [...current, { role: 'user', content: outgoing, created_at: new Date().toISOString() }]);
    try {
      const activeSession = await currentSession();
      const response = await sendAgentMessageWithContext(activeSession.id, {
        message: outgoing,
        scopePolicyId: dashboard?.active_scope?.id || null,
        strategy,
        vector,
        targetUri,
        fileIds: fileArtifacts.map((file) => file.id),
        operatorName,
        agentName,
      });
      setSession(response.session);
      setMessages((current) => [...current, {
        role: 'assistant',
        content: response.response || 'No response returned.',
        created_at: new Date().toISOString(),
      }]);
      setDashboard((current) => ({ ...(current || {}), actions: response.actions || current?.actions || [] }));
    } catch (error) {
      setMessages((current) => [...current, {
        role: 'assistant',
        content: `I could not reach the agent API: ${error.message}. Check backend health and model provider status.`,
        created_at: new Date().toISOString(),
      }]);
    } finally {
      setBusy(false);
    }
  };

  const uploadFiles = async (event) => {
    const files = Array.from(event.target.files || []);
    event.target.value = '';
    if (!files.length) return;
    setUploading(true);
    try {
      const uploaded = [];
      for (const file of files) {
        uploaded.push(await uploadFileArtifact(file));
      }
      setFileArtifacts((current) => [...current, ...uploaded]);
      toast({ title: 'File context attached', status: 'success' });
    } catch (error) {
      toast({ title: 'File upload failed', description: error.message, status: 'error' });
    } finally {
      setUploading(false);
    }
  };

  const analyzeAttachedFiles = () => {
    if (!fileArtifacts.length) return;
    sendMessage(`Analyze the attached uploaded file context and summarize defensive findings, affected assets, CVEs if present, and safe next steps.`);
  };

  const runIntelLookup = async (mode) => {
    if (!intelQuery.trim()) return;
    setIntelLoading(true);
    setIntelMode(mode);
    try {
      const response = mode === 'cve'
        ? await lookupCve(intelQuery)
        : mode === 'metadata'
          ? await publicMetadataLookup(intelQuery)
          : await safeOsintLookup(intelQuery);
      setIntelResults(response.results || []);
    } catch (error) {
      toast({ title: 'Safe intelligence lookup failed', description: error.message, status: 'error' });
    } finally {
      setIntelLoading(false);
    }
  };

  const approveAction = async (actionId) => {
    await approveAgentAction(actionId);
    await loadDashboard();
  };

  const rejectAction = async (actionId) => {
    await rejectAgentAction(actionId);
    await loadDashboard();
  };

  const connectTerminal = () => {
    terminalSocket.current?.close();
    if (!availableRuntimeKeys.has(runtime)) {
      toast({ title: 'Runtime unavailable', description: `${runtime} is not implemented yet.`, status: 'info' });
      return;
    }
    const socket = createAgentTerminalSocket(runtime, (message) => setTerminalOutput((current) => `${current}${message}`));
    socket.onopen = () => {
      setTerminalConnected(true);
      setTerminalOutput((current) => `${current}\n[connected:${runtime}]\n`);
    };
    socket.onclose = () => setTerminalConnected(false);
    socket.onerror = () => {
      setTerminalConnected(false);
      toast({ title: 'Terminal connection failed', status: 'error' });
    };
    terminalSocket.current = socket;
  };

  const sendTerminalInput = () => {
    if (!terminalInput.trim() || terminalSocket.current?.readyState !== WebSocket.OPEN) return;
    terminalSocket.current.send(`${terminalInput}\n`);
    setTerminalInput('');
  };

  if (loading) {
    return (
      <Flex pt="180px" justify="center">
        <Spinner size="xl" color="brand.400" />
      </Flex>
    );
  }

  return (
    <Box pt={{ base: '130px', md: '80px', xl: '80px' }} bg={pageBg} minH="100vh">
      <Flex justify="space-between" align={{ base: 'start', lg: 'center' }} direction={{ base: 'column', lg: 'row' }} gap={4} mb={6}>
        <Box>
          <Heading size="lg" fontWeight="900" letterSpacing="-0.04em">Agent Lab</Heading>
          <Text fontSize="sm" color={muted}>Operator: {operatorName} · Agent: {agentName}</Text>
        </Box>
        <HStack>
          <Badge colorScheme="green" borderRadius="full" px={3}>Approval-gated</Badge>
          <Badge colorScheme="blue" borderRadius="full" px={3}>Safe OSINT only</Badge>
        </HStack>
      </Flex>

      <SimpleGrid columns={{ base: 1, md: 4 }} gap={4} mb={5}>
        <CardBox><Stat><StatLabel>Session</StatLabel><StatNumber fontSize="lg">{session?.id?.slice(0, 8) || 'New'}</StatNumber></Stat></CardBox>
        <CardBox><Stat><StatLabel>Pending Approvals</StatLabel><StatNumber fontSize="lg">{pendingActions.length}</StatNumber></Stat></CardBox>
        <CardBox><Stat><StatLabel>Jobs</StatLabel><StatNumber fontSize="lg">{jobs.length}</StatNumber></Stat></CardBox>
        <CardBox><Stat><StatLabel>File Context</StatLabel><StatNumber fontSize="lg">{fileArtifacts.length}</StatNumber></Stat></CardBox>
      </SimpleGrid>

      <Tabs colorScheme="brand" variant="soft-rounded">
        <TabList flexWrap="wrap">
          <Tab>Chat</Tab>
          <Tab>Safe Intelligence</Tab>
          <Tab>Runtime Terminal</Tab>
          <Tab>Activity</Tab>
        </TabList>
        <TabPanels>
          <TabPanel px={0}>
            <SimpleGrid columns={{ base: 1, xl: 3 }} gap={5}>
              <CardBox gridColumn={{ base: 'span 1', xl: 'span 2' }}>
                <VStack align="stretch" spacing={4} minH="540px">
                  <Box flex="1" overflowY="auto" maxH="520px" pr={2}>
                    <VStack align="stretch" spacing={4}>
                      {messages.length === 0 ? (
                        <Alert status="info" borderRadius="16px"><AlertIcon />Ask a defensive question, attach file context, or request a scoped validation plan.</Alert>
                      ) : messages.map((message, index) => (
                        <MessageBubble key={`${message.created_at || index}-${index}`} message={message} operatorName={operatorName} agentName={agentName} />
                      ))}
                      {busy ? <HStack><Spinner size="sm" /><Text color={muted}>Thinking, checking context, and applying policy...</Text></HStack> : null}
                      <div ref={messagesEndRef} />
                    </VStack>
                  </Box>

                  {fileArtifacts.length ? (
                    <HStack flexWrap="wrap">
                      {fileArtifacts.map((file) => (
                        <Badge key={file.id} colorScheme="purple" borderRadius="full" px={3}>{file.original_filename}</Badge>
                      ))}
                      <Button size="xs" onClick={analyzeAttachedFiles} isDisabled={busy}>Analyze attached files</Button>
                    </HStack>
                  ) : null}

                  <HStack align="end">
                    <input ref={fileInputRef} type="file" multiple style={{ display: 'none' }} onChange={uploadFiles} />
                    <Button leftIcon={<MdAttachFile />} onClick={() => fileInputRef.current?.click()} isLoading={uploading}>Attach</Button>
                    <Textarea
                      value={input}
                      onChange={(event) => setInput(event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key === 'Enter' && !event.shiftKey) {
                          event.preventDefault();
                          sendMessage();
                        }
                      }}
                      placeholder="Ask for defensive analysis, scoped validation planning, CVE context, or uploaded-file review."
                      rows={2}
                    />
                    <Button colorScheme="brand" rightIcon={<MdSend />} onClick={() => sendMessage()} isLoading={busy} isDisabled={!input.trim()}>Send</Button>
                  </HStack>
                </VStack>
              </CardBox>

              <CardBox>
                <Heading size="sm" mb={4}>Scope & Strategy</Heading>
                <VStack align="stretch" spacing={3}>
                  <Input value={scopeName} onChange={(event) => setScopeName(event.target.value)} placeholder="Scope name" />
                  <Textarea value={inScope} onChange={(event) => setInScope(event.target.value)} placeholder={'approved.example.com\n192.168.1.0/24'} rows={4} />
                  <Textarea value={exclusions} onChange={(event) => setExclusions(event.target.value)} placeholder={'excluded.example.com\nno destructive testing'} rows={3} />
                  <Select value={strategy} onChange={(event) => setStrategy(event.target.value)}>
                    <option value="passive">Passive recon</option>
                    <option value="standard">Standard</option>
                    <option value="deep">Deep safe research</option>
                  </Select>
                  <Select value={vector} onChange={(event) => setVector(event.target.value)}>
                    <option value="web">Web application</option>
                    <option value="network">Network services</option>
                    <option value="cve">CVE intelligence</option>
                    <option value="file_intelligence">File intelligence</option>
                    <option value="safe_osint">Safe OSINT intelligence</option>
                  </Select>
                  <Input value={targetUri} onChange={(event) => setTargetUri(event.target.value)} placeholder="Optional approved target URI" />
                  <Button colorScheme="brand" onClick={saveScope}>Save Scope</Button>
                </VStack>
              </CardBox>
            </SimpleGrid>
          </TabPanel>

          <TabPanel px={0}>
            <CardBox>
              <Heading size="sm" mb={2}>Safe OSINT Intelligence</Heading>
              <Text color={muted} fontSize="sm" mb={4}>Defensive public-source lookups only. No dark web marketplace or exploit-instruction workflows.</Text>
              <HStack mb={4}>
                <Input value={intelQuery} onChange={(event) => setIntelQuery(event.target.value)} placeholder="CVE-2024-..., domain, product, or public asset" />
                <Button leftIcon={<MdSearch />} onClick={() => runIntelLookup('cve')} isLoading={intelLoading && intelMode === 'cve'}>CVE Lookup</Button>
                <Button onClick={() => runIntelLookup('safe_osint')} isLoading={intelLoading && intelMode === 'safe_osint'}>Safe OSINT</Button>
                <Button onClick={() => runIntelLookup('metadata')} isLoading={intelLoading && intelMode === 'metadata'}>Metadata</Button>
              </HStack>
              <VStack align="stretch" spacing={3}>
                {intelResults.map((result, index) => (
                  <Box key={`${result.url}-${index}`} p={4} border="1px solid" borderColor="whiteAlpha.200" borderRadius="16px">
                    <Link href={result.url} isExternal fontWeight="800" color="brand.400">{result.title || result.url}</Link>
                    <Text fontSize="sm" color={muted} mt={2}>{result.snippet}</Text>
                  </Box>
                ))}
                {!intelResults.length ? <Text color={muted}>No lookup results yet.</Text> : null}
              </VStack>
            </CardBox>
          </TabPanel>

          <TabPanel px={0}>
            <SimpleGrid columns={{ base: 1, lg: 4 }} gap={4} mb={5}>
              {capabilities.map((item) => (
                <RuntimeCard key={item.key} runtime={item} selected={runtime === item.key} onSelect={setRuntime} />
              ))}
            </SimpleGrid>
            <CardBox>
              <HStack justify="space-between" mb={4}>
                <Heading size="sm">Runtime Terminal</Heading>
                <HStack>
                  <Select value={runtime} onChange={(event) => setRuntime(event.target.value)} maxW="180px">
                    {capabilities.map((item) => <option key={item.key} value={item.key}>{item.label}</option>)}
                  </Select>
                  <Button leftIcon={<MdTerminal />} onClick={connectTerminal} isDisabled={!availableRuntimeKeys.has(runtime)}>Connect</Button>
                  <Badge colorScheme={terminalConnected ? 'green' : 'gray'}>{terminalConnected ? 'Connected' : 'Idle'}</Badge>
                </HStack>
              </HStack>
              {!availableRuntimeKeys.has(runtime) ? (
                <Alert status="info" borderRadius="16px" mb={4}><AlertIcon />{runtime === 'windows' ? 'Windows Runner — Phase 3 pending' : 'Metasploit Lab — Phase 3 pending, local lab only'}</Alert>
              ) : null}
              <Box bg={terminalBg} color="green.200" borderRadius="16px" p={4} minH="260px" maxH="380px" overflowY="auto" whiteSpace="pre-wrap" fontFamily="monospace" fontSize="sm">
                {terminalOutput || 'Connect to Linux or Python runtime to view terminal output.'}
              </Box>
              <HStack mt={4}>
                <Input value={terminalInput} onChange={(event) => setTerminalInput(event.target.value)} onKeyDown={(event) => event.key === 'Enter' && sendTerminalInput()} placeholder="Terminal input" isDisabled={!terminalConnected} />
                <Button onClick={sendTerminalInput} isDisabled={!terminalConnected || !terminalInput.trim()}>Send</Button>
              </HStack>
            </CardBox>
          </TabPanel>

          <TabPanel px={0}>
            <Accordion allowMultiple defaultIndex={[0]}>
              <AccordionItem>
                <AccordionButton><Box flex="1" textAlign="left">Approvals ({pendingActions.length})</Box><AccordionIcon /></AccordionButton>
                <AccordionPanel>
                  <VStack align="stretch">
                    {pendingActions.map((action) => (
                      <Box key={action.id} p={4} border="1px solid" borderColor="orange.300" borderRadius="16px">
                        <HStack justify="space-between" mb={2}><Badge>{action.runner_image}</Badge><Badge colorScheme={action.status === 'blocked' ? 'red' : 'orange'}>{action.status}</Badge></HStack>
                        <Text fontFamily="monospace" fontSize="sm" mb={3}>{action.command}</Text>
                        <HStack><Button size="sm" leftIcon={<MdCheckCircle />} onClick={() => approveAction(action.id)} isDisabled={action.status === 'blocked'}>Approve</Button><Button size="sm" leftIcon={<MdCancel />} variant="outline" onClick={() => rejectAction(action.id)}>Reject</Button></HStack>
                      </Box>
                    ))}
                    {!pendingActions.length ? <Text color={muted}>No pending approvals.</Text> : null}
                  </VStack>
                </AccordionPanel>
              </AccordionItem>
              <AccordionItem>
                <AccordionButton><Box flex="1" textAlign="left">Jobs Feed ({jobs.length})</Box><AccordionIcon /></AccordionButton>
                <AccordionPanel>{jobs.length ? jobs.map((job) => <Text key={job.id} fontSize="sm">{job.status} · {job.runner_image} · {job.command}</Text>) : <Text color={muted}>No jobs yet.</Text>}</AccordionPanel>
              </AccordionItem>
              <AccordionItem>
                <AccordionButton><Box flex="1" textAlign="left">Evidence & Artifacts ({artifacts.length})</Box><AccordionIcon /></AccordionButton>
                <AccordionPanel>{artifacts.length ? artifacts.map((artifact) => <Text key={artifact.id} fontSize="sm">{artifact.title || artifact.kind}</Text>) : <Text color={muted}>No artifacts yet.</Text>}</AccordionPanel>
              </AccordionItem>
            </Accordion>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </Box>
  );
}
