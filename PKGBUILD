# Maintainer: Daniel Puentes (ElectroBridges) <alejodaniel378@gmail.com>
pkgname=ebsv-git
pkgver=0.1.0
pkgrel=1
pkgdesc="ElectroBridges Solution Visor (EBSV) - Fast, lightweight image viewer for Arch Linux and Wayland"
arch=('any')
url="https://github.com/Electrobridges/Ebsv"
license=('MIT')
depends=('python' 'python-pyqt6' 'python-pillow' 'python-send2trash' 'qt6-wayland' 'qt6-svg' 'qt6-imageformats')
makedepends=('git' 'python-build' 'python-installer' 'python-wheel' 'python-setuptools')
optdepends=(
    'wl-clipboard: Native Wayland clipboard copy support'
)
provides=('ebsv')
conflicts=('ebsv')
source=("git+https://github.com/Electrobridges/Ebsv.git")
sha256sums=('SKIP')

pkgver() {
    cd "${srcdir}/ebsv"
    git describe --long --tags --always 2>/dev/null | sed 's/\([^-]*-g\)/r\1/;s/-/./g' || echo "0.1.0"
}

build() {
    cd "${srcdir}/ebsv"
    python -m build --wheel --no-isolation
}

package() {
    cd "${srcdir}/ebsv"
    python -m installer --destdir="${pkgdir}" dist/*.whl

    install -Dm644 ebsv.desktop "${pkgdir}/usr/share/applications/ebsv.desktop"
    install -Dm644 assets/ebsv.svg "${pkgdir}/usr/share/icons/hicolor/scalable/apps/ebsv.svg"
    install -Dm644 assets/ebsv.png "${pkgdir}/usr/share/icons/hicolor/256x256/apps/ebsv.png"
    install -Dm644 LICENSE "${pkgdir}/usr/share/licenses/${pkgname}/LICENSE"
}
