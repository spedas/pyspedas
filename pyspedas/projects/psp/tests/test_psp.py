import os
import tempfile
import unittest
from unittest.mock import Mock, patch
import numpy as np
from pyspedas.projects.psp.config import CONFIG
from pyspedas.tplot_tools import data_exists
import pyspedas

global_display = False

class LoadTestCases(unittest.TestCase):
    def test_unpublished_data(self):
        """
            this test doesn't load any data, since the username/pw is invalid
        """
        # no password
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_RTN', username='hello')
        # invalid password
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_RTN', username='hello', password='world')
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_SC', username='hello', password='world')
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_SC_1min', username='hello', password='world')
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_RTN_1min', username='hello', password='world')
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_RTN_4_Sa_per_Cyc', username='hello', password='world')
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_SC_4_Sa_per_Cyc', username='hello', password='world')
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='sqtn_rfs_V1V2', username='hello', password='world')
        fields_vars = pyspedas.projects.psp.fields(trange=['2025-12-08', '2025-12-08/06:00'], datatype='sqtn_rfs_V3V4', username='hello', password='world')
        spc = pyspedas.projects.psp.spc(trange=['2018-11-5', '2018-11-5/06:00'], username='hello', password='world')
        spi = pyspedas.projects.psp.spi(trange=['2018-11-5', '2018-11-5/06:00'], username='hello', password='world')

    def test_fields_berkeley_multiple_versions(self):
        trange = ['2025-01-01/12:00:00', '2025-01-01/13:00:00']

        fields_vars = pyspedas.projects.psp.fields(trange=trange,
                   datatype='mag_RTN_4_Sa_per_Cyc',
                   time_clip=True,
                   username='none',
                   password='none')

        var_dat = pyspedas.get_data('psp_fld_l2_mag_RTN_4_Sa_per_Cyc')

        # If multiple versions are loaded in the same call, times will be non-monotonic
        t = var_dat.times
        dt = t[1:]-t[0:-1]
        dtmin = np.min(dt)
        self.assertTrue(dtmin > 0.0)

    def test_fields_berkeley_explicit_version(self):
        trange = ['2025-01-01/12:00:00', '2025-01-01/13:00:00']

        fields_vars = pyspedas.projects.psp.fields(trange=trange,
                   datatype='mag_RTN_4_Sa_per_Cyc',
                   time_clip=True,
                   username='none',
                   password='none',
                   version='v02')

        var_dat = pyspedas.get_data('psp_fld_l2_mag_RTN_4_Sa_per_Cyc')

        # If multiple versions are loaded in the same call, times will be non-monotonic
        t = var_dat.times
        dt = t[1:]-t[0:-1]
        dtmin = np.min(dt)
        self.assertTrue(dtmin > 0.0)


    def test_fields_sqtn_rfs_v1v1_explicit_version(self):
        trange = ['2025-03-17/00:00:00', '2025-03-18/00:00:00']

        fields_vars = pyspedas.projects.psp.fields(trange=trange,
                                                   datatype='sqtn_rfs_v1v2',
                                                   time_clip=True,version='v2.1')
        self.assertTrue('electron_density' in fields_vars)

    def test_fields_sqtn_rfs_v3v4_explicit_version(self):
        trange = ['2025-12-08/00:00:00', '2025-12-08/00:00:00']

        # 2026-03-12  CDAWeb has not been running their normal ingest processes due to a server
        # relocation.  They haven't picked these files up from Berkeley yet, so I've used the uppercase
        # datatype and specified a username and password to get the load routine to use the SPRG server
        # instead of SPDF.

        fields_vars = pyspedas.projects.psp.fields(trange=trange,
                                                   datatype='sqtn_rfs_V3V4',
                                                   time_clip=True,version='v2.1',username='hello', password='world')
        self.assertTrue('electron_density' in fields_vars)

    def test_load_dfb_dbm_dvac(self):
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='dfb_dbm_dvac', level='l2')
        self.assertTrue(data_exists('psp_fld_l2_dfb_dbm_dvac12'))

    def test_load_fld_data(self):
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_rtn', level='l2', time_clip=True)
        self.assertTrue(data_exists('psp_fld_l2_mag_RTN'))
        filtered = pyspedas.projects.psp.filter_fields('psp_fld_l2_mag_RTN', [4, 16])
        self.assertTrue(data_exists('psp_fld_l2_mag_RTN_004016'))
        filtered = pyspedas.projects.psp.filter_fields('psp_fld_l2_mag_RTN', 0)
        self.assertTrue(data_exists('psp_fld_l2_mag_RTN_000'))
        filtered = pyspedas.projects.psp.filter_fields('psp_fld_l2_mag_RTN', [4, 16], keep=True)
    
    def test_load_fld_data_prefix_none(self):
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_rtn', level='l2', time_clip=True, prefix=None)
        self.assertTrue(data_exists('psp_fld_l2_mag_RTN'))

    def test_load_fld_data_suffix_none(self):
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_rtn', level='l2', time_clip=True, suffix=None)
        self.assertTrue(data_exists('psp_fld_l2_mag_RTN'))

    def test_load_fld_data_prefix_suffix(self):
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_rtn', level='l2', time_clip=True, prefix='pre_', suffix='_suf')
        self.assertTrue(data_exists('pre_psp_fld_l2_mag_RTN_suf'))

    def test_load_fld_1min(self):
        fields_vars = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_rtn_1min', level='l2')
        filtered = pyspedas.projects.psp.filter_fields('psp_fld_l2_mag_RTN_1min', [4, 16])
        self.assertTrue(data_exists('psp_fld_l2_mag_RTN_1min'))
        self.assertTrue(data_exists('psp_fld_l2_quality_flags'))
        notplot = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_rtn_1min', level='l2', notplot=True)
        self.assertTrue('psp_fld_l2_mag_RTN_1min' in notplot.keys())

    def test_load_fld_rtn_4_per_cyc(self):
        fields = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_rtn_4_per_cycle', level='l2')
        filtered = pyspedas.projects.psp.filter_fields('psp_fld_l2_mag_RTN_4_Sa_per_Cyc', [4, 16])
        self.assertTrue(data_exists('psp_fld_l2_mag_RTN_4_Sa_per_Cyc'))
        self.assertTrue(data_exists('psp_fld_l2_quality_flags'))

    def test_load_fld_sc_4_per_cyc(self):
        fields = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='mag_sc_4_per_cycle',
                                     level='l2')
        filtered = pyspedas.projects.psp.filter_fields('psp_fld_l2_mag_SC_4_Sa_per_Cyc', [4, 16])
        self.assertTrue(data_exists('psp_fld_l2_mag_SC_4_Sa_per_Cyc'))
        self.assertTrue(data_exists('psp_fld_l2_quality_flags'))

    def test_load_sqtn_rfs_v1v2(self):
        fields = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='sqtn_rfs_v1v2')
        filtered = pyspedas.projects.psp.filter_fields('electron_density', [4, 16])
        self.assertTrue(data_exists('electron_density'))
        self.assertTrue(data_exists('electron_core_temperature'))

    def test_load_sqtn_rfs_v3v4(self):
        # 2026-03-12  Using upper case datatype and specifying username/password to force the request
        # to go to the Berkeley SPRG server rather than SPDF.  SPDF has paused their ingest process and
        # hasn't picked these files up yet.
        fields = pyspedas.projects.psp.fields(trange=['2025-12-08', '2025-12-08/06:00'], datatype='sqtn_rfs_V3V4', username='hello', password='world')
        filtered = pyspedas.projects.psp.filter_fields('electron_density', [4, 16])
        self.assertTrue(data_exists('electron_density'))
        self.assertTrue(data_exists('electron_core_temperature'))

    def test_load_dfb_dc_spec(self):
        fields = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='dfb_dc_spec')
        filtered = pyspedas.projects.psp.filter_fields('psp_fld_l2_dfb_dc_spec_dV12hg', [4, 16])
        self.assertTrue(data_exists('psp_fld_l2_dfb_dc_spec_dV12hg'))
        self.assertTrue(data_exists('psp_fld_l2_dfb_dc_spec_SCMdlfhg'))

    def test_load_dfb_ac_xspec(self):
        fields = pyspedas.projects.psp.fields(trange=['2018-11-5', '2018-11-5/06:00'], datatype='dfb_ac_xspec')
        filtered = pyspedas.projects.psp.filter_fields('psp_fld_l2_dfb_ac_xspec_power_ch1_SCMdlfhg', [4, 16])
        self.assertTrue(data_exists('psp_fld_l2_dfb_ac_xspec_power_ch1_SCMdlfhg'))
        self.assertTrue(data_exists('psp_fld_l2_dfb_ac_xspec_power_ch1_SCMdlfhg'))

    def test_load_spc_data(self):
        spc_vars = pyspedas.projects.psp.spc(trange=['2018-11-5', '2018-11-6'], datatype='l3i', level='l3')
        self.assertTrue(data_exists('psp_spc_np_fit'))
        self.assertTrue(data_exists('psp_spc_np_fit_uncertainty'))
        self.assertTrue(data_exists('psp_spc_wp_fit'))
        self.assertTrue(data_exists('psp_spc_vp_fit_SC'))
        self.assertTrue(data_exists('psp_spc_vp_fit_RTN'))
        self.assertTrue(data_exists('psp_spc_np1_fit'))

    def test_load_spc_data_prefix_none(self):
        spc_vars = pyspedas.projects.psp.spc(trange=['2018-11-5', '2018-11-6'], datatype='l3i', level='l3', prefix=None)
        self.assertTrue(data_exists('psp_spc_np_fit'))

    def test_load_spc_data_suffix_none(self):
        spc_vars = pyspedas.projects.psp.spc(trange=['2018-11-5', '2018-11-6'], datatype='l3i', level='l3', suffix=None)
        self.assertTrue(data_exists('psp_spc_np_fit'))
    
    def test_load_spc_data_suffix(self):
        spc_vars = pyspedas.projects.psp.spc(trange=['2018-11-5', '2018-11-6'], datatype='l3i', level='l3', prefix='pre_', suffix='_suf')
        self.assertTrue(data_exists('pre_psp_spc_np_fit_suf'))

    def test_load_spc_data_varnames(self):
        spc_vars = pyspedas.projects.psp.spc(trange=['2018-11-5', '2018-11-6'], datatype='l3i', level='l3', varnames=['np_fit'])
        self.assertTrue(data_exists('psp_spc_np_fit'))

    def test_load_spe_data(self):
        spe_vars = pyspedas.projects.psp.spe(trange=['2018-11-5', '2018-11-6'], datatype='spa_sf1_32e', level='l2')
        self.assertTrue(data_exists('psp_spe_EFLUX'))
        self.assertTrue(data_exists('psp_spe_QUALITY_FLAG'))
    
    def test_load_spe_data_prefix_none(self):
        spe_vars = pyspedas.projects.psp.spe(trange=['2018-11-5', '2018-11-6'], datatype='spa_sf1_32e', level='l2', prefix=None)
        self.assertTrue(data_exists('psp_spe_EFLUX'))
    
    def test_load_spe_data_suffix_none(self):
        spe_vars = pyspedas.projects.psp.spe(trange=['2018-11-5', '2018-11-6'], datatype='spa_sf1_32e', level='l2', suffix=None)
        self.assertTrue(data_exists('psp_spe_EFLUX'))
    
    def test_load_spe_data_prefix_suffix(self):
        spe_vars = pyspedas.projects.psp.spe(trange=['2018-11-5', '2018-11-6'], datatype='spa_sf1_32e', level='l2', prefix='pre_', suffix='_suf')
        self.assertTrue(data_exists('pre_psp_spe_EFLUX_suf'))

    def test_load_spi_data(self):
        spi_vars = pyspedas.projects.psp.spi(trange=['2018-11-5', '2018-11-6'], datatype='spi_sf0a_mom_inst', level='l3')
        self.assertTrue(data_exists('psp_spi_DENS'))
        self.assertTrue(data_exists('psp_spi_VEL'))
        self.assertTrue(data_exists('psp_spi_T_TENSOR'))
        self.assertTrue(data_exists('psp_spi_TEMP'))
        self.assertTrue(data_exists('psp_spi_EFLUX_VS_ENERGY'))
        self.assertTrue(data_exists('psp_spi_EFLUX_VS_THETA'))
        self.assertTrue(data_exists('psp_spi_EFLUX_VS_PHI'))

    def test_load_spi_data_prefix_none(self):
        spi_vars = pyspedas.projects.psp.spi(trange=['2018-11-5', '2018-11-6'], datatype='spi_sf0a_mom_inst', level='l3', prefix=None)
        self.assertTrue(data_exists('psp_spi_DENS'))
    
    def test_load_spi_data_suffix_none(self):
        spi_vars = pyspedas.projects.psp.spi(trange=['2018-11-5', '2018-11-6'], datatype='spi_sf0a_mom_inst', level='l3', suffix=None)
        self.assertTrue(data_exists('psp_spi_DENS'))
    
    def test_load_spi_data_prefix_suffix(self):
        spi_vars = pyspedas.projects.psp.spi(trange=['2018-11-5', '2018-11-6'], datatype='spi_sf0a_mom_inst', level='l3', prefix='pre_', suffix='_suf')
        self.assertTrue(data_exists('pre_psp_spi_DENS_suf'))

    def _check_local_span_files(self, loader, level, filenames):
        """
        Put one file per datatype in a local data tree laid out like SPDF, then
        check that no_update=True returns only the file for the requested datatype.
        """
        with tempfile.TemporaryDirectory() as data_dir:
            paths = {}
            for datatype, stem in filenames.items():
                folder = os.path.join(data_dir, 'sweap', loader.__name__, level, datatype, '2024')
                os.makedirs(folder)
                paths[datatype] = os.path.join(folder, f'psp_swp_{stem}_20240330_v04.cdf')
                open(paths[datatype], 'w').close()

            with patch.dict(CONFIG, {'local_data_dir': data_dir}):
                for datatype, path in paths.items():
                    with self.subTest(datatype=datatype):
                        files = loader(trange=['2024-03-30', '2024-03-31'], datatype=datatype,
                                       level=level, no_update=True, downloadonly=True)
                        self.assertEqual(files, [path])

    def test_spi_no_update_selects_datatype(self):
        # Issue 1609: requests for protons (sf00) returned the alpha (sf0a) file
        self._check_local_span_files(pyspedas.projects.psp.spi, 'l3', {
            'spi_sf00_l3_mom': 'spi_sf00_l3_mom',
            'spi_sf0a_l3_mom': 'spi_sf0a_l3_mom',
            'spi_sf00_mom_inst': 'spi_sf00_l3_mom_inst',
            'spi_sf0a_mom_inst': 'spi_sf0a_l3_mom_inst',
        })
        self._check_local_span_files(pyspedas.projects.psp.spi, 'l2', {
            'spi_sf00_8dx32ex8a': 'spi_sf00_l2_8dx32ex8a',
            'spi_sf01_8dx32ex8a': 'spi_sf01_l2_8dx32ex8a',
        })

    def test_spe_no_update_selects_datatype(self):
        self._check_local_span_files(pyspedas.projects.psp.spe, 'l3', {
            'spa_sf0_pad': 'spa_sf0_l3_pad',
            'spb_sf0_pad': 'spb_sf0_l3_pad',
            'spe_sf0_pad': 'spe_sf0_l3_pad',
        })
        self._check_local_span_files(pyspedas.projects.psp.spe, 'l2', {
            'spa_sf0_16ax8dx32e': 'spa_sf0_l2_16ax8dx32e',
            'spb_sf0_16ax8dx32e': 'spb_sf0_l2_16ax8dx32e',
            'spa_sf1_32e': 'spa_sf1_l2_32e',
            'spb_sf1_32e': 'spb_sf1_l2_32e',
        })

    def _check_epi_files(self, loader, products):
        """
        Put two versions of two days of every product in a local data tree laid out
        like SPDF, then check that a request returns only files of its datatype, with
        no_update=True and from a mocked SPDF listing.
        """
        instrument = loader.__name__
        days = ['20240101', '20240102']

        def names(datatype, versions):
            return [f'psp_isois-{instrument}_l2-{products[datatype]}_{day}_{version}.cdf'
                    for day in days for version in versions]

        def listing(url, **kwargs):
            datatype = url.split('/')[-3]
            return Mock(status_code=200, text=''.join(
                f'<a href="{name}">{name}</a>' for name in names(datatype, ['v26', 'v27'])))

        with tempfile.TemporaryDirectory() as data_dir, \
                patch.dict(CONFIG, {'local_data_dir': data_dir, 'no_download': False}), \
                patch('pyspedas.utilities.download.sleep'), \
                patch('pyspedas.utilities.download.configure_retry_session') as session, \
                patch('pyspedas.utilities.download.download_file', side_effect=lambda **args: args['filename']):
            session.return_value.get.side_effect = listing
            folders = {datatype: os.path.join(data_dir, 'isois', instrument, 'l2', datatype, '2024')
                       for datatype in products}
            for datatype, folder in folders.items():
                os.makedirs(folder)
                for name in names(datatype, ['v26', 'v27']):
                    open(os.path.join(folder, name), 'w').close()

            def request(datatype, **kwargs):
                return loader(trange=['2024-01-01', '2024-01-03'], datatype=datatype, level='l2',
                              downloadonly=True, **kwargs)

            for datatype, folder in folders.items():
                for no_update in (True, False):
                    for version, expected in ((None, 'v27'), ('v26', 'v26')):
                        with self.subTest(datatype=datatype, no_update=no_update, version=version):
                            files = request(datatype, no_update=no_update, version=version)
                            self.assertEqual([os.path.normpath(file) for file in files],
                                             [os.path.join(folder, name) for name in names(datatype, [expected])])

            # A product that is not in the local data must not be replaced by another one
            for datatype, folder in folders.items():
                with self.subTest(datatype=datatype, local_files='missing'):
                    os.rename(folder, data_dir + '_moved')
                    try:
                        self.assertEqual(request(datatype, no_update=True), [])
                    finally:
                        os.rename(data_dir + '_moved', folder)

    def test_epihi_selects_datatype(self):
        # Issue 1634: requests for het, let1 and let2 rates returned the merged_rates1s file
        products = {'merged_rates1s': 'second-rates'}
        for telescope in ('het', 'let1', 'let2'):
            for resolution, seconds in (('10s', 10), ('1min', 60), ('5min', 300), ('1h', 3600)):
                products[f'{telescope}_rates{resolution}'] = f'{telescope}-rates{seconds}'
        self._check_epi_files(pyspedas.projects.psp.epihi, products)

    def test_epilo_selects_datatype(self):
        self._check_epi_files(pyspedas.projects.psp.epilo, {'ic': 'ic', 'pe': 'pe'})

    def test_load_epihi_data(self):
        epihi_vars = pyspedas.projects.psp.epihi(trange=['2018-11-5', '2018-11-5/06:00'], datatype='let1_rates1h', level='l2')
        self.assertTrue(data_exists('psp_epihi_B_He_Rate'))
        self.assertTrue(data_exists('psp_epihi_R1A_He_BIN'))
        self.assertTrue(data_exists('psp_epihi_R3B_He_BIN'))
        self.assertTrue(data_exists('psp_epihi_R6A_He_BIN'))
    
    def test_load_epihi_data_prefix_none(self):
        epihi_vars = pyspedas.projects.psp.epihi(trange=['2018-11-5', '2018-11-5/06:00'], datatype='let1_rates1h', level='l2', prefix=None)
        self.assertTrue(data_exists('psp_epihi_B_He_Rate'))
    
    def test_load_epihi_data_suffix_none(self):
        epihi_vars = pyspedas.projects.psp.epihi(trange=['2018-11-5', '2018-11-5/06:00'], datatype='let1_rates1h', level='l2', suffix=None)
        self.assertTrue(data_exists('psp_epihi_B_He_Rate'))

    def test_load_epihi_data_prefix_suffix(self):
        epihi_vars = pyspedas.projects.psp.epihi(trange=['2018-11-5', '2018-11-5/06:00'], datatype='let1_rates1h', level='l2', prefix='pre_', suffix='_suf')
        self.assertTrue(data_exists('pre_psp_epihi_B_He_Rate_suf'))

    def test_load_epi_data(self):
        epilo_vars = pyspedas.projects.psp.epi()
        self.assertTrue(data_exists('psp_isois_HET_A_Electrons_Rate_TS'))
        self.assertTrue(data_exists('psp_isois_HET_A_H_Rate_TS'))
        self.assertTrue(data_exists('psp_isois_A_H_Rate_TS'))
        self.assertTrue(data_exists('psp_isois_A_Heavy_Rate_TS'))
        self.assertTrue(data_exists('psp_isois_H_CountRate_ChanP_SP'))
        self.assertTrue(data_exists('psp_isois_Electron_CountRate_ChanE'))

    def test_load_epi_data_prefix_none(self):
        epilo_vars = pyspedas.projects.psp.epi(prefix=None)
        self.assertTrue(data_exists('psp_isois_HET_A_Electrons_Rate_TS'))

    def test_load_epi_data_suffix_none(self):
        epilo_vars = pyspedas.projects.psp.epi(suffix=None)
        self.assertTrue(data_exists('psp_isois_HET_A_Electrons_Rate_TS'))

    def test_fields_rfs_default_l3(self):
        trange = ['2020-08-05/12:00', '2020-08-05/20:00']
        vars = pyspedas.projects.psp.fields(trange=trange, time_clip=True, datatype='rfs_hfr')
        self.assertTrue('psp_fld_l3_rfs_hfr_auto_averages_ch0_V1V2' in vars)

    def test_fields_non_rfs_default_l2(self):
        trange = ['2020-08-05/12:00', '2020-08-05/20:00']
        vars = pyspedas.projects.psp.fields(trange=trange, time_clip=True, datatype='mag_RTN_4_Sa_per_Cyc')
        self.assertTrue('psp_fld_l2_mag_RTN_4_Sa_per_Cyc' in vars)

    def test_l3_filtering(self):
        import pyspedas.projects.psp as psp
        from pyspedas import tplot, options

        # Load data during a rotation

        trange = ['2020-08-05/12:00', '2020-08-05/20:00']
        psp.fields(trange=trange, time_clip=True, datatype='rfs_hfr', level='l3')

        # Set scale to show variation during rotation

        options('psp_fld_l3_rfs_hfr_auto_averages_ch0_V1V2', 'zrange', [1e-17, 5e-17])

        # Filter out data during rotation

        psp.filter_fields('psp_fld_l3_rfs_hfr_auto_averages_ch0_V1V2', [8])

        # Plot data, filtered data, and attitude data showing rotation

        tplot(['psp_fld_l3_rfs_hfr_auto_averages_ch0_V1V2',
               'psp_fld_l3_rfs_hfr_auto_averages_ch0_V1V2_008',
               'psp_fld_l3_rfs_hfr_ch0_V1V2_J2000'],display=global_display, save_png='psp_l3filter.png')
        self.assertTrue(data_exists('psp_fld_l3_rfs_hfr_auto_averages_ch0_V1V2_008'))

    def test_load_epi_data_prefix_suffix(self):
        epilo_vars = pyspedas.projects.psp.epi(prefix='pre_', suffix='_suf')
        self.assertTrue(data_exists('pre_psp_isois_HET_A_Electrons_Rate_TS_suf'))

    def test_downloadonly(self):
        files = pyspedas.projects.psp.epilo(downloadonly=True)
        self.assertTrue(os.path.exists(files[0]))


if __name__ == '__main__':
    unittest.main()
