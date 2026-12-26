"""Physical and RFC protocol constants."""

MSS_BYTES = 1460

# RFC 6298 retransmission timer parameters
ALPHA_RTO = 0.125
BETA_RTO = 0.25
K_RTO = 4.0
RTO_INITIAL_S = 1.0
RTO_MIN_S = 0.2
RTO_MAX_S = 60.0

# RFC 9438 TCP CUBIC parameters (BETA_CUBIC is the window retention factor)
C_CUBIC = 0.4
BETA_CUBIC = 0.7
ALPHA_CUBIC = 3.0 * (1.0 - BETA_CUBIC) / (1.0 + BETA_CUBIC)

# Initial and floor congestion window parameters (in MSS segments)
INITIAL_CWND_SEGMENTS = 1
INITIAL_SSTHRESH_SEGMENTS = 64
MIN_SSTHRESH_SEGMENTS = 2
MIN_CWND_SEGMENTS = 1
