import React, { useEffect, useState } from 'react';
import { Box, Button,Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Typography } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import { DataGrid } from '@mui/x-data-grid';
import { getRoles, createRole, deleteRole, updateRole } from '../api/users/apiUser';
import { useAuth } from '../auth/authContext';
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import IconButton from '@mui/material/IconButton';
import RoleForm from './RoleCreateUpdate'
import {ToastAlert} from '../components/ToastAlert'; 

function Role() {
  const { hasPermission } = useAuth();
  const [roledata, setRoleData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [rowcount, setRowCount] = useState(0);
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(10);
  const [success, setSucessMessage] = useState(null);
  const [error, setErrorMessage] = useState(null);
  const [formMode, setFormMode] = useState(null); // 'create' | 'edit'
  const [editingRole, setEditingRole] = useState(null);
  const [deleteRow, setDeleteRow] = useState(null);
  const [openDialog, setOpenDialog] = useState(false);

  useEffect(() => {
    fetchRoles();
  }, [page, pageSize]);

  const fetchRoles = async () => {
    setLoading(true);
    try {
      const response = await getRoles({ page: page + 1, per_page: pageSize });
      const data = response.data;
      setRoleData(data.result || []);
      setRowCount(data.total_count || 0);
    } catch (error) {
      console.error('Error fetching roles:', error);
      setRoleData([]);
      setRowCount(0);
    } finally {
      setLoading(false);
    }
  };

  const handleEdit = (row) => {
    setEditingRole(row);
    setFormMode('edit');
  };
  const handleDeleteConfirmation = (row) => {
    setDeleteRow(row);
    setOpenDialog(true);
  };
  const handleDelete = async () => {
      try {
        await deleteRole(deleteRow.id);
        setSucessMessage('Role deleted successfully');
        fetchRoles(); // refresh table
      } catch (error) {
        setErrorMessage(error.response?.data?.error || 'Failed to delete role');
      }
      setOpenDialog(false);
  };

  const handleFormSubmit = async (data) => {
    if (formMode === 'edit') {
      await updateRole(editingRole.id, data).then(response => {
        setSucessMessage(response.data.success);
        setErrorMessage(null);
        setFormMode(null);
        setEditingRole(null);
        fetchRoles(); // refresh table
      }).catch(error => {
        setErrorMessage(error.response.data.error || 'Failed to update role');
        setSucessMessage(null);
      });
    } else {
      console.log('Creating role:', data);
      // TODO: API call to create role
      await createRole(data).then(response => {
        setSucessMessage(response.data.success);
        setErrorMessage(null);
        setFormMode(null);
        setEditingRole(null);
        fetchRoles(); // refresh table
      }).catch(error => {
        setErrorMessage(error.response.data.error || 'Failed to create role');
        setSucessMessage(null);
      });
    }
    
  };

  return (
    <Box sx={{ width: '100%', maxWidth: { sm: '100%', md: '1700px' } }}>
      <Dialog open={openDialog} onClose={() => setOpenDialog(false)}>
        <DialogTitle>Confirm Deletion</DialogTitle>
        <DialogContent>
          <Typography>Are you sure you want to delete this item?</Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpenDialog(false)}>Cancel</Button>
          <Button onClick={handleDelete} color="error" variant="contained">
            Delete
          </Button>
        </DialogActions>
      </Dialog>
      {formMode === null && hasPermission('role', 'create') && (
        <Box sx={{ mb: 2, display: 'flex', justifyContent: 'flex-end' }}>
          <Button
            startIcon={<AddIcon />}
            variant="contained"
            color="primary"
            onClick={() => setFormMode('create')}
          >
            Add New Role
          </Button>
        </Box>
      )}

      {formMode ? (
        <RoleForm
          onCancel={() => {
            setFormMode(null);
            setEditingRole(null);
          }}
          onSubmit={handleFormSubmit}
          defaultData={formMode === 'edit' ? editingRole : null}
        />
      ) : (
        <Box sx={{ width: '100%', overflowX: 'auto', height: 'calc(125vh - 200px)' }}>
          <Box sx={{ p: 2, minWidth: 600, height: '100%' }}>
            <DataGrid
              rows={roledata}
              columns={[
                { field: 'id', headerName: 'ID', flex: 2 },
                { field: 'name', headerName: 'Role Name', flex: 2 },
                {
                  field: 'actions',
                  headerName: 'Actions',
                  flex: 1,
                  sortable: false,
                  renderCell: (params) => (
                    <>
                      {hasPermission('role', 'edit') && (
                        <IconButton onClick={() => handleEdit(params.row)} sx={{ mr: 1 }}>
                          <EditIcon color="primary" />
                        </IconButton>
                      )}
                      {hasPermission('role', 'delete') && (
                        <IconButton onClick={() => handleDeleteConfirmation(params.row)}>
                          <DeleteIcon color="error" />
                        </IconButton>
                      )}
                    </>
                  )
                }
              ]}
              paginationMode="server"
              pageSizeOptions={[10, 20, 50]}
              pageSize={[10,20,50]}
              paginationModel={{ page, pageSize }}
              rowCount={rowcount}
              loading={loading}
              onPaginationModelChange={(model) => {
                setPage(model.page);
                setPageSize(model.pageSize);
              }}
            />
          </Box>
        </Box>
      )}
        {error && (
            <ToastAlert
              msg={ typeof error === 'string' ? error: 'Something went wrong' }
              p_open={true}
              p_vertical="top"
              p_horizontal="right"
              hideduration={6000}
              p_severity={'error'}
            />
          )}
          {success && (
            <ToastAlert
              msg={ typeof success === 'string' ? success: 'Something went wrong' }
              p_open={true}
              p_vertical="top"
              p_horizontal="right"
              hideduration={6000}
              p_severity={'success'}
            />
          )}
    </Box>
    
  );
}

export default Role;
