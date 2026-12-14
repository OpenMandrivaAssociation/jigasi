# Matches the Jitsi Meet stable set stable/jitsi-meet_11509.
# jigasi 8e050ed (git describe v1.1-422-g8e050ed).
#
# The Maven repository is vendored. ABF has no network. It includes the
# *.MBI lifecycle plugins from /usr/share/maven/toolchain.

Name:		jigasi
Version:	1.1.422
Release:	1
Summary:	Jitsi gateway for SIP
License:	Apache-2.0
Group:		System/Servers
URL:		https://github.com/jitsi/jigasi
Source0:	jigasi-%{version}.tar.gz
Source1:	jigasi-maven-repo-%{version}.tar.zst
Source2:	jigasi.service
Source3:	jigasi.config
BuildArch:	noarch
# lib/*.jar is a private classpath. module-info in those jars asks for
# jmod() names nothing provides, and Jigasi is not launched as modules.
%global __requires_exclude ^jmod\\(
%global __provides_exclude ^jmod\\(
BuildRequires:	jdk-current
BuildRequires:	maven
BuildRequires:	zstd
Requires:	java-headless >= 17
Requires:	curl
Requires:	jq

%description
Jigasi is a SIP gateway for Jitsi Meet. It can dial a phone into a
meeting, and it can place an outbound call from a meeting. It is a
separate package from jitsi-meet and can run on its own host.

Fill in /etc/jitsi/jigasi/config and sip-communicator.properties before
starting it. The service is not started from rpm. Outbound calls also
need a Jigasi brewery room on the Prosody host and a matching
jicofo.jigasi.brewery-jid.

%prep
%autosetup -p1 -n jigasi-%{version}
mkdir -p m2
zstd -dc %{SOURCE1} | tar -C m2 -xf -
# Drop resolver tracking. Those files name the repository URLs of the
# machine that filled the cache, and Maven 3.10 refuses a jar whose
# repository id is not in this build. The cache is complete.
find m2 -name '_remote.repositories' -delete
find m2 -name '*.lastUpdated' -delete

%build
set -o pipefail
# Ignore the host settings. The vendored repository already contains the
# *.MBI lifecycle plugins, and offline mode does not consult file:// repos.
cat > settings.xml << 'EOF'
<settings>
  <interactiveMode>false</interactiveMode>
  <offline>true</offline>
  <mirrors>
    <mirror>
      <id>maven-default-http-blocker</id>
      <mirrorOf>external:http:*</mirrorOf>
      <name>Block accidental http</name>
      <url>http://0.0.0.0/</url>
      <blocked>true</blocked>
    </mirror>
  </mirrors>
</settings>
EOF
printf '<settings></settings>\n' > global-settings.xml
export MAVEN_OPTS="-Xmx4g"
MVNFLAGS="-o -B -s $PWD/settings.xml -gs $PWD/global-settings.xml -Dmaven.repo.local=$PWD/m2 -DskipTests -Dassembly.skipAssembly=true -Dcheckstyle.skip=true"
mvn $MVNFLAGS package
mvn $MVNFLAGS dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory="$PWD/target/lib"
test -s target/jigasi-*.jar
test -s target/lib/slf4j-api-*.jar
bad=$(find target/lib \( -name 'junit-*.jar' -o -name '*-tests.jar' \) -print)
if [ -n "$bad" ]; then
	echo "test jars on the runtime classpath:" >&2
	printf '%s\n' "$bad" >&2
	exit 1
fi

%install
install -d %{buildroot}%{_datadir}/jigasi/lib
install -m 0755 jigasi.sh %{buildroot}%{_datadir}/jigasi/jigasi.sh
install -m 0755 script/graceful_shutdown.sh %{buildroot}%{_datadir}/jigasi/graceful_shutdown.sh
install -m 0644 target/jigasi-*.jar %{buildroot}%{_datadir}/jigasi/jigasi.jar
install -m 0644 target/lib/*.jar %{buildroot}%{_datadir}/jigasi/lib/
install -D -m 0644 %{SOURCE2} %{buildroot}%{_unitdir}/jigasi.service

install -d %{buildroot}%{_sysconfdir}/jitsi/jigasi
install -m 0644 lib/logging.properties \
	%{buildroot}%{_sysconfdir}/jitsi/jigasi/logging.properties
install -m 0640 jigasi-home/sip-communicator.properties \
	%{buildroot}%{_sysconfdir}/jitsi/jigasi/sip-communicator.properties
install -m 0640 %{SOURCE3} %{buildroot}%{_sysconfdir}/jitsi/jigasi/config

mkdir -p %{buildroot}%{_sysusersdir}
cat > %{buildroot}%{_sysusersdir}/jigasi.conf << 'EOF'
g jitsi -
u jigasi - "Jitsi Gateway for SIP" /var/lib/jigasi /sbin/nologin
m jigasi jitsi
EOF

install -d %{buildroot}%{_localstatedir}/log/jitsi
install -d %{buildroot}%{_localstatedir}/lib/jigasi

%post
if [ -x /usr/bin/systemd-sysusers ]; then
	systemd-sysusers %{_sysusersdir}/jigasi.conf || :
fi
chown jigasi:jitsi %{_localstatedir}/lib/jigasi || :
echo "Edit /etc/jitsi/jigasi/config and sip-communicator.properties, then systemctl enable --now jigasi" >&2

%files
%doc README.md
%license LICENSE
%{_datadir}/jigasi
%{_unitdir}/jigasi.service
%{_sysusersdir}/jigasi.conf
%dir %{_sysconfdir}/jitsi
%dir %attr(0750,root,jitsi) %{_sysconfdir}/jitsi/jigasi
%config(noreplace) %attr(0640,root,jitsi) %{_sysconfdir}/jitsi/jigasi/config
%config(noreplace) %attr(0640,root,jitsi) %{_sysconfdir}/jitsi/jigasi/sip-communicator.properties
%config(noreplace) %attr(0640,root,jitsi) %{_sysconfdir}/jitsi/jigasi/logging.properties
%dir %attr(0775,root,jitsi) %{_localstatedir}/log/jitsi
%dir %attr(0750,jigasi,jitsi) %{_localstatedir}/lib/jigasi
