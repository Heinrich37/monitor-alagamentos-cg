// A02Parser.h - Parser do protocolo UART do sensor ultrassônico A02YYUW.
//
// Este arquivo NÃO depende do Arduino, para poder ser testado no PC
// (ver tests/test_a02_parser.cpp).
//
// Formato do quadro (4 bytes), conforme documentação do fabricante
// (DFRobot, SKU SEN0311 - confirme no wiki oficial):
//   byte 0: 0xFF           (cabeçalho)
//   byte 1: DATA_H         (byte alto da distância em mm)
//   byte 2: DATA_L         (byte baixo da distância em mm)
//   byte 3: SUM            = (0xFF + DATA_H + DATA_L) & 0xFF
//   distância_mm = DATA_H * 256 + DATA_L
#pragma once
#include <stdint.h>

namespace a02 {

enum class FrameStatus : uint8_t {
    Ok = 0,           // quadro válido
    Incomplete,       // ainda não chegaram 4 bytes
    BadHeader,        // byte inicial diferente de 0xFF
    BadChecksum       // soma não confere
};

struct Frame {
    FrameStatus status = FrameStatus::Incomplete;
    uint16_t distance_mm = 0;
};

inline uint8_t checksum(uint8_t h, uint8_t l) {
    return static_cast<uint8_t>((0xFFu + h + l) & 0xFFu);
}

// Valida 4 bytes já alinhados.
inline Frame parseFrame(const uint8_t* b) {
    Frame f;
    if (b[0] != 0xFF) { f.status = FrameStatus::BadHeader; return f; }
    if (checksum(b[1], b[2]) != b[3]) { f.status = FrameStatus::BadChecksum; return f; }
    f.status = FrameStatus::Ok;
    f.distance_mm = static_cast<uint16_t>((b[1] << 8) | b[2]);
    return f;
}

// Parser incremental: alimente byte a byte; retorna um Frame com status
// Ok ou BadChecksum quando um quadro se completa; Incomplete caso contrário.
// Bytes fora de alinhamento (sem cabeçalho) são descartados, e o parser
// ressincroniza no próximo 0xFF.
class StreamParser {
public:
    Frame feed(uint8_t byte) {
        Frame out;
        if (_n == 0) {
            if (byte != 0xFF) { ++_dropped; return out; }   // procura cabeçalho
            _buf[_n++] = byte;
            return out;
        }
        _buf[_n++] = byte;
        if (_n < 4) return out;
        _n = 0;
        out = parseFrame(_buf);
        if (out.status == FrameStatus::Ok) ++_ok; else ++_bad;
        // Se o checksum falhou, pode ser desalinhamento: tenta ressincronizar
        // a partir do próximo 0xFF dentro do próprio buffer.
        if (out.status != FrameStatus::Ok) {
            for (int i = 1; i < 4; ++i) {
                if (_buf[i] == 0xFF) {
                    int k = 0;
                    for (int j = i; j < 4; ++j) _buf[k++] = _buf[j];
                    _n = static_cast<uint8_t>(k);
                    break;
                }
            }
        }
        return out;
    }
    void reset() { _n = 0; }
    uint32_t okCount() const { return _ok; }
    uint32_t badCount() const { return _bad; }
    uint32_t droppedBytes() const { return _dropped; }

private:
    uint8_t _buf[4] = {0, 0, 0, 0};
    uint8_t _n = 0;
    uint32_t _ok = 0, _bad = 0, _dropped = 0;
};

} // namespace a02
