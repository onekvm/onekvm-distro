// Command webrtc-fps measures complete video frames received
// from OneKVM's WebRTC endpoint without involving browser rendering.
package main

import (
	"bytes"
	"crypto/tls"
	"encoding/json"
	"flag"
	"fmt"
	"net/http"
	"os"
	"sync/atomic"
	"time"

	"github.com/pion/webrtc/v4"
)

type offerResponse struct {
	SDP       string `json:"sdp"`
	Type      string `json:"type"`
	SessionID string `json:"session_id"`
}

func main() {
	host := flag.String("host", "", "OneKVM host or base URL (required)")
	duration := flag.Duration("duration", 10*time.Second, "measurement duration")
	timeout := flag.Duration("timeout", 10*time.Second, "connection and first-frame timeout")
	codec := flag.String("codec", "h264", "video codec to offer: h264 or h265")
	minimumFPS := flag.Float64("min-fps", 0, "fail when FPS is below this value")
	username := flag.String("username", "", "HTTP Basic authentication username")
	password := flag.String("password", "", "HTTP Basic authentication password")
	insecure := flag.Bool("insecure", false, "skip TLS certificate verification for a test device")
	flag.Parse()
	if *host == "" {
		fmt.Fprintln(os.Stderr, "-host is required")
		flag.Usage()
		os.Exit(2)
	}
	if *duration <= 0 || *timeout <= 0 {
		fmt.Fprintln(os.Stderr, "duration and timeout must be positive")
		os.Exit(2)
	}
	if *codec != "h264" && *codec != "h265" {
		fmt.Fprintln(os.Stderr, "codec must be h264 or h265")
		os.Exit(2)
	}

	baseURL := *host
	if len(baseURL) < 7 || (baseURL[:7] != "http://" && (len(baseURL) < 8 || baseURL[:8] != "https://")) {
		baseURL = "http://" + baseURL
	}
	transport := http.DefaultTransport.(*http.Transport).Clone()
	if *insecure {
		transport.TLSClientConfig = &tls.Config{InsecureSkipVerify: true} // #nosec G402 -- explicit test-only flag
	}
	defer transport.CloseIdleConnections()
	client := &http.Client{Transport: transport}

	mediaEngine := &webrtc.MediaEngine{}
	capability := webrtc.RTPCodecCapability{
		MimeType: webrtc.MimeTypeH264, ClockRate: 90000,
		SDPFmtpLine: "level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=42e02a",
	}
	payloadType := webrtc.PayloadType(106)
	if *codec == "h265" {
		capability = webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeH265, ClockRate: 90000}
		payloadType = 116
	}
	check(mediaEngine.RegisterCodec(webrtc.RTPCodecParameters{
		RTPCodecCapability: capability,
		PayloadType:        payloadType,
	}, webrtc.RTPCodecTypeVideo))
	api := webrtc.NewAPI(webrtc.WithMediaEngine(mediaEngine))
	peer, err := api.NewPeerConnection(webrtc.Configuration{})
	check(err)
	defer peer.Close()

	if _, err = peer.AddTransceiverFromKind(webrtc.RTPCodecTypeVideo, webrtc.RTPTransceiverInit{
		Direction: webrtc.RTPTransceiverDirectionRecvonly,
	}); err != nil {
		check(err)
	}
	if _, err = peer.CreateDataChannel("control", nil); err != nil {
		check(err)
	}

	var frames atomic.Uint64
	var mediaBytes atomic.Uint64
	firstFrame := make(chan struct{}, 1)
	peer.OnTrack(func(track *webrtc.TrackRemote, _ *webrtc.RTPReceiver) {
		if track.Kind() != webrtc.RTPCodecTypeVideo {
			return
		}
		go func() {
			for {
				packet, _, readErr := track.ReadRTP()
				if readErr != nil {
					return
				}
				if packet.Marker {
					frames.Add(1)
					select {
					case firstFrame <- struct{}{}:
					default:
					}
				}
				mediaBytes.Add(uint64(len(packet.Payload)))
			}
		}()
	})

	offer, err := peer.CreateOffer(nil)
	check(err)
	gatheringDone := webrtc.GatheringCompletePromise(peer)
	check(peer.SetLocalDescription(offer))
	select {
	case <-gatheringDone:
	case <-time.After(*timeout):
		check(fmt.Errorf("ICE gathering timed out"))
	}

	requestBody, err := json.Marshal(map[string]string{
		"sdp": peer.LocalDescription().SDP, "type": "offer",
	})
	check(err)
	request, err := http.NewRequest(http.MethodPost, baseURL+"/api/webrtc/offer", bytes.NewReader(requestBody))
	check(err)
	request.Header.Set("Content-Type", "application/json")
	if *username != "" {
		request.SetBasicAuth(*username, *password)
	}
	response, err := client.Do(request)
	check(err)
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		check(fmt.Errorf("WebRTC offer failed: %s", response.Status))
	}
	var answer offerResponse
	check(json.NewDecoder(response.Body).Decode(&answer))
	defer closeSession(client, baseURL, answer.SessionID, *username, *password)
	check(peer.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeAnswer, SDP: answer.SDP}))

	select {
	case <-firstFrame:
	case <-time.After(*timeout):
		check(fmt.Errorf("first WebRTC video frame timed out"))
	}
	frames.Store(0)
	mediaBytes.Store(0)
	started := time.Now()
	time.Sleep(*duration)
	elapsed := time.Since(started).Seconds()
	count := frames.Load()
	fps := float64(count) / elapsed
	bitrateKbps := float64(mediaBytes.Load()*8) / elapsed / 1000
	fmt.Printf("frames=%d fps=%.2f bitrate_kbps=%.1f duration=%.3fs\n", count, fps, bitrateKbps, elapsed)
	if fps < *minimumFPS {
		fmt.Fprintf(os.Stderr, "FAIL: %.2f FPS is below %.2f FPS\n", fps, *minimumFPS)
		os.Exit(1)
	}
}

func closeSession(client *http.Client, baseURL, sessionID, username, password string) {
	body, err := json.Marshal(map[string]string{"session_id": sessionID})
	if err != nil {
		return
	}
	request, err := http.NewRequest(http.MethodPost, baseURL+"/api/webrtc/close", bytes.NewReader(body))
	if err != nil {
		return
	}
	request.Header.Set("Content-Type", "application/json")
	if username != "" {
		request.SetBasicAuth(username, password)
	}
	response, err := client.Do(request)
	if err == nil {
		response.Body.Close()
	}
}

func check(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
