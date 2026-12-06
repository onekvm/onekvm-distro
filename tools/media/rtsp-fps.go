package main

import (
	"errors"
	"flag"
	"fmt"
	"os"
	"sync"
	"sync/atomic"
	"time"

	"github.com/bluenviron/gortsplib/v5"
	"github.com/bluenviron/gortsplib/v5/pkg/base"
	"github.com/bluenviron/gortsplib/v5/pkg/format"
	"github.com/bluenviron/gortsplib/v5/pkg/format/rtph264"
	"github.com/bluenviron/gortsplib/v5/pkg/format/rtph265"
	"github.com/pion/rtp"
)

func main() {
	urlValue := flag.String("url", "rtsp://127.0.0.1:8554/onekvm", "RTSP stream URL")
	duration := flag.Duration("duration", 10*time.Second, "measurement duration")
	minimumFPS := flag.Float64("min-fps", 0, "fail when FPS is below this value")
	flag.Parse()
	if *duration <= 0 {
		fmt.Fprintln(os.Stderr, "duration must be positive")
		os.Exit(2)
	}

	streamURL, err := base.ParseURL(*urlValue)
	if err != nil {
		fatal(err)
	}
	tcp := gortsplib.ProtocolTCP
	client := gortsplib.Client{Scheme: streamURL.Scheme, Host: streamURL.Host, Protocol: &tcp}
	if err := client.Start(); err != nil {
		fatal(err)
	}
	defer client.Close()

	description, _, err := client.Describe(streamURL)
	if err != nil {
		fatal(err)
	}
	var (
		h264Format *format.H264
		h265Format *format.H265
	)
	media := description.FindFormat(&h264Format)
	codec := "H.264"
	if media == nil {
		media = description.FindFormat(&h265Format)
		codec = "H.265"
	}
	if media == nil {
		fatal(errors.New("RTSP stream does not contain H.264 or H.265 video"))
	}
	if _, err := client.Setup(description.BaseURL, media, 0, 0); err != nil {
		fatal(err)
	}

	var frames atomic.Uint64
	var rtpFrames atomic.Uint64
	var bytes atomic.Uint64
	var measuring atomic.Bool
	var firstFrameOnce sync.Once
	firstFrame := make(chan struct{})
	if h264Format != nil {
		decoder, err := h264Format.CreateDecoder()
		if err != nil {
			fatal(err)
		}
		client.OnPacketRTP(media, h264Format, func(packet *rtp.Packet) {
			if packet.Marker {
				if measuring.Load() {
					rtpFrames.Add(1)
				} else {
					firstFrameOnce.Do(func() { close(firstFrame) })
				}
			}
			accessUnit, decodeErr := decoder.Decode(packet)
			if decodeErr != nil {
				if !errors.Is(decodeErr, rtph264.ErrNonStartingPacketAndNoPrevious) &&
					!errors.Is(decodeErr, rtph264.ErrMorePacketsNeeded) {
					fmt.Fprintf(os.Stderr, "decode RTP/H.264: %v\n", decodeErr)
				}
				return
			}
			if !measuring.Load() {
				return
			}
			frames.Add(1)
			for _, nal := range accessUnit {
				bytes.Add(uint64(len(nal)))
			}
		})
	} else {
		decoder, err := h265Format.CreateDecoder()
		if err != nil {
			fatal(err)
		}
		client.OnPacketRTP(media, h265Format, func(packet *rtp.Packet) {
			if packet.Marker {
				if measuring.Load() {
					rtpFrames.Add(1)
				} else {
					firstFrameOnce.Do(func() { close(firstFrame) })
				}
			}
			accessUnit, decodeErr := decoder.Decode(packet)
			if decodeErr != nil {
				if !errors.Is(decodeErr, rtph265.ErrNonStartingPacketAndNoPrevious) &&
					!errors.Is(decodeErr, rtph265.ErrMorePacketsNeeded) {
					fmt.Fprintf(os.Stderr, "decode RTP/H.265: %v\n", decodeErr)
				}
				return
			}
			if !measuring.Load() {
				return
			}
			frames.Add(1)
			for _, nal := range accessUnit {
				bytes.Add(uint64(len(nal)))
			}
		})
	}
	if _, err := client.Play(nil); err != nil {
		fatal(err)
	}
	select {
	case <-firstFrame:
	case <-time.After(5 * time.Second):
		fatal(errors.New("timed out waiting for the first RTSP frame"))
	}

	startedAt := time.Now()
	measuring.Store(true)
	time.Sleep(*duration)
	measuring.Store(false)
	elapsed := time.Since(startedAt)
	frameCount := frames.Load()
	rtpFrameCount := rtpFrames.Load()
	fps := float64(frameCount) / elapsed.Seconds()
	rtpFPS := float64(rtpFrameCount) / elapsed.Seconds()
	throughput := float64(bytes.Load()*8) / elapsed.Seconds() / 1_000_000
	fmt.Printf(
		"codec=%s frames=%d fps=%.2f rtp_frames=%d rtp_fps=%.2f throughput=%.2f Mbit/s\n",
		codec, frameCount, fps, rtpFrameCount, rtpFPS, throughput,
	)
	if rtpFPS < *minimumFPS {
		fmt.Fprintf(os.Stderr, "FAIL: %.2f RTP FPS is below %.2f FPS\n", rtpFPS, *minimumFPS)
		os.Exit(1)
	}
}

func fatal(err error) {
	fmt.Fprintln(os.Stderr, err)
	os.Exit(1)
}
