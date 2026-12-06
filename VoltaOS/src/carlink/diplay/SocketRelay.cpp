#include "SocketRelay.h"

#include <QFile>
#include <QSocketNotifier>
#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

namespace {
constexpr qsizetype MaxPending = 65536;

void removeNotifier(QSocketNotifier *&notifier)
{
    if (!notifier) return;
    notifier->setEnabled(false);
    notifier->deleteLater();
    notifier = nullptr;
}

void closeSocket(int &descriptor)
{
    if (descriptor >= 0) ::close(descriptor);
    descriptor = -1;
}
}

SocketRelay::~SocketRelay()
{
    stop();
}

QString SocketRelay::start(int bluetoothSocket)
{
    if (m_server >= 0 || m_worker >= 0 || !m_directory.isValid()) return {};
    const QString path = m_directory.filePath(QStringLiteral("rfcomm"));
    const auto name = QFile::encodeName(path);
    sockaddr_un address{};
    if (name.size() >= static_cast<qsizetype>(sizeof(address.sun_path))) return {};
    address.sun_family = AF_UNIX;
    std::memcpy(address.sun_path, name.constData(), name.size());

    m_bluetooth = ::fcntl(bluetoothSocket, F_DUPFD_CLOEXEC, 0);
    m_server = ::socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
    if (m_bluetooth < 0 || m_server < 0 ||
        ::bind(m_server, reinterpret_cast<sockaddr *>(&address), sizeof(address)) != 0 ||
        ::listen(m_server, 1) != 0) {
        stop();
        return {};
    }
    m_listener = new QSocketNotifier(m_server, QSocketNotifier::Read, this);
    connect(m_listener, &QSocketNotifier::activated, this, &SocketRelay::acceptWorker);
    return path;
}

void SocketRelay::acceptWorker()
{
    m_worker = ::accept4(m_server, nullptr, nullptr, SOCK_NONBLOCK | SOCK_CLOEXEC);
    if (m_worker < 0) {
        if (errno != EINTR && errno != EAGAIN && errno != EWOULDBLOCK) fail();
        return;
    }
    removeNotifier(m_listener);
    closeSocket(m_server);
    startDirection(m_toWorker, m_bluetooth, m_worker);
    startDirection(m_toPhone, m_worker, m_bluetooth);
}

void SocketRelay::startDirection(Direction &direction, int source, int destination)
{
    direction.source = source;
    direction.destination = destination;
    direction.reader = new QSocketNotifier(source, QSocketNotifier::Read, this);
    direction.writer = new QSocketNotifier(destination, QSocketNotifier::Write, this);
    direction.writer->setEnabled(false);
    connect(direction.reader, &QSocketNotifier::activated, this, [this, &direction] { read(direction); });
    connect(direction.writer, &QSocketNotifier::activated, this, [this, &direction] { write(direction); });
}

void SocketRelay::read(Direction &direction)
{
    char bytes[8192];
    const auto limit = qMin<qsizetype>(sizeof(bytes), MaxPending - direction.pending.size());
    const auto count = ::recv(direction.source, bytes, limit, MSG_DONTWAIT);
    if (count > 0) {
        direction.pending.append(bytes, count);
    } else if (count == 0) {
        direction.eof = true;
    } else if (errno != EINTR && errno != EAGAIN && errno != EWOULDBLOCK) {
        fail();
        return;
    }
    write(direction);
}

void SocketRelay::write(Direction &direction)
{
    if (!direction.pending.isEmpty()) {
        const auto count = ::send(direction.destination, direction.pending.constData(),
                                  direction.pending.size(), MSG_DONTWAIT | MSG_NOSIGNAL);
        if (count > 0) direction.pending.remove(0, count);
        if (count < 0 && errno != EINTR && errno != EAGAIN && errno != EWOULDBLOCK) {
            fail();
            return;
        }
    }
    direction.writer->setEnabled(!direction.pending.isEmpty());
    direction.reader->setEnabled(!direction.eof && direction.pending.size() < MaxPending);
    if (direction.eof && direction.pending.isEmpty())
        ::shutdown(direction.destination, SHUT_WR);
}

void SocketRelay::stop()
{
    for (auto *direction : {&m_toWorker, &m_toPhone}) {
        removeNotifier(direction->reader);
        removeNotifier(direction->writer);
        *direction = {};
    }
    removeNotifier(m_listener);
    closeSocket(m_worker);
    closeSocket(m_bluetooth);
    closeSocket(m_server);
    if (m_directory.isValid()) QFile::remove(m_directory.filePath(QStringLiteral("rfcomm")));
}

void SocketRelay::fail()
{
    stop();
    emit failed();
}
