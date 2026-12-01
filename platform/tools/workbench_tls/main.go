// SPDX-FileCopyrightText: 2026 m5agent contributors
// SPDX-License-Identifier: MIT

// Terminates TLS for a browser workbench peer using in-memory pipes.
package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"math/big"
	"net"
	"regexp"
	"syscall/js"
	"time"
)

const maxChunk = 32 * 1024
const maxFlows = 2

type flow struct {
	tcp, wire net.Conn
	inbound   chan []byte
	replies   chan []byte
	onEvent   js.Value
	closed    chan struct{}
}

var hostPattern = regexp.MustCompile(`^[a-z0-9]([a-z0-9.-]{0,127}[a-z0-9])?$`)
var flows = map[int]*flow{}
var config *tls.Config

func ephemeralCertificate(host string) (*tls.Config, []byte, error) {
	caKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return nil, nil, err
	}
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return nil, nil, err
	}
	ca := &x509.Certificate{
		SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "Local fixture CA"},
		NotBefore: time.Unix(0, 0), NotAfter: time.Date(2090, 1, 1, 0, 0, 0, 0, time.UTC),
		IsCA: true, BasicConstraintsValid: true, KeyUsage: x509.KeyUsageCertSign,
	}
	caDer, err := x509.CreateCertificate(rand.Reader, ca, ca, &caKey.PublicKey, caKey)
	if err != nil {
		return nil, nil, err
	}
	leaf := &x509.Certificate{
		SerialNumber: big.NewInt(2), Subject: pkix.Name{CommonName: host}, DNSNames: []string{host},
		NotBefore: ca.NotBefore, NotAfter: ca.NotAfter, BasicConstraintsValid: true,
		KeyUsage: x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
	}
	leafDer, err := x509.CreateCertificate(rand.Reader, leaf, ca, &key.PublicKey, caKey)
	if err != nil {
		return nil, nil, err
	}
	tlsConfig := &tls.Config{
		Certificates: []tls.Certificate{{Certificate: [][]byte{leafDer, caDer}, PrivateKey: key}},
		MinVersion:   tls.VersionTLS12, SessionTicketsDisabled: true,
	}
	return tlsConfig, caDer, nil
}

func jsBytes(data []byte) js.Value {
	dst := js.Global().Get("Uint8Array").New(len(data))
	js.CopyBytesToJS(dst, data)
	return dst
}

func configure(_ js.Value, args []js.Value) any {
	if len(args) != 1 || len(flows) != 0 || !hostPattern.MatchString(args[0].String()) {
		return nil
	}
	cfg, ca, err := ephemeralCertificate(args[0].String())
	if err != nil {
		return nil
	}
	config = cfg
	return jsBytes(ca)
}

func closeFlow(id int) {
	item, ok := flows[id]
	if !ok {
		return
	}
	delete(flows, id)
	close(item.closed)
	_ = item.tcp.Close()
	_ = item.wire.Close()
}

func open(_ js.Value, args []js.Value) any {
	if len(args) != 2 || config == nil || len(flows) >= maxFlows ||
		args[0].Type() != js.TypeNumber || args[1].Type() != js.TypeFunction {
		return false
	}
	id := args[0].Int()
	if id <= 0 || flows[id] != nil {
		return false
	}
	tcp, wire := net.Pipe()
	item := &flow{
		tcp: tcp, wire: wire, inbound: make(chan []byte, 8), replies: make(chan []byte, 4),
		onEvent: args[1], closed: make(chan struct{}),
	}
	flows[id] = item
	go item.receiveCiphertext()
	go item.sendCiphertext()
	go item.serve(id)
	return true
}

func (item *flow) receiveCiphertext() {
	for {
		select {
		case data := <-item.inbound:
			if _, err := item.wire.Write(data); err != nil {
				return
			}
		case <-item.closed:
			return
		}
	}
}

func (item *flow) sendCiphertext() {
	var data [maxChunk]byte
	for {
		n, err := item.wire.Read(data[:])
		if n > 0 {
			item.onEvent.Invoke("ciphertext", jsBytes(data[:n]))
		}
		if err != nil {
			return
		}
	}
}

func (item *flow) serve(id int) {
	defer closeFlow(id)
	server := tls.Server(item.tcp, config)
	if err := server.SetDeadline(time.Now().Add(15 * time.Second)); err != nil {
		item.onEvent.Invoke("failed")
		return
	}
	if err := server.Handshake(); err != nil {
		item.onEvent.Invoke("failed")
		return
	}
	if err := server.SetDeadline(time.Now().Add(90 * time.Second)); err != nil {
		return
	}
	item.onEvent.Invoke("handshake", int(server.ConnectionState().Version))
	go func() {
		for {
			select {
			case reply := <-item.replies:
				if reply == nil {
					_ = server.CloseWrite()
					return
				}
				if _, err := server.Write(reply); err != nil {
					return
				}
			case <-item.closed:
				return
			}
		}
	}()
	var data [maxChunk]byte
	for {
		n, err := server.Read(data[:])
		if n > 0 {
			item.onEvent.Invoke("plaintext", jsBytes(data[:n]))
		}
		if err != nil {
			item.onEvent.Invoke("closed")
			return
		}
	}
}

func queue(args []js.Value, plaintext bool) bool {
	if len(args) != 2 || args[0].Type() != js.TypeNumber ||
		!args[1].InstanceOf(js.Global().Get("Uint8Array")) {
		return false
	}
	item := flows[args[0].Int()]
	size := args[1].Get("byteLength").Int()
	if item == nil || size == 0 || size > maxChunk {
		return false
	}
	data := make([]byte, size)
	js.CopyBytesToGo(data, args[1])
	queue := item.inbound
	if plaintext {
		queue = item.replies
	}
	select {
	case queue <- data:
		return true
	default:
		return false
	}
}

func finish(_ js.Value, args []js.Value) any {
	if len(args) != 1 || args[0].Type() != js.TypeNumber {
		return false
	}
	item := flows[args[0].Int()]
	if item == nil {
		return false
	}
	select {
	case item.replies <- nil:
		return true
	default:
		return false
	}
}

func main() {
	global := js.Global()
	global.Set("fixtureTlsConfigure", js.FuncOf(configure))
	global.Set("fixtureTlsOpen", js.FuncOf(open))
	global.Set("fixtureTlsFinish", js.FuncOf(finish))
	global.Set("fixtureTlsFeed", js.FuncOf(func(_ js.Value, args []js.Value) any { return queue(args, false) }))
	global.Set("fixtureTlsReply", js.FuncOf(func(_ js.Value, args []js.Value) any { return queue(args, true) }))
	global.Set("fixtureTlsClose", js.FuncOf(func(_ js.Value, args []js.Value) any {
		if len(args) == 1 && args[0].Type() == js.TypeNumber {
			closeFlow(args[0].Int())
		}
		return nil
	}))
	global.Get("onFixtureTlsReady").Invoke()
	select {}
}
