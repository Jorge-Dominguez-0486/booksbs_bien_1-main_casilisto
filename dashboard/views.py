from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Q
from decimal import Decimal, InvalidOperation


from tienda.models import Pedido, Libro, Genero, Autor, ContenidoLibro


from .forms import (
    LibroForm, UserForm, GeneroForm, AutorForm, 
    NuevoUsuarioForm, PedidoStatusForm, ContenidoLibroForm,
    ContenidoBulkForm
)


def es_admin(user):
    return user.is_staff or user.is_superuser



@login_required
@user_passes_test(es_admin)
def vista_dashboard_home(request):
    num_pedidos = Pedido.objects.count()
    num_libros = Libro.objects.count()
    num_usuarios = User.objects.count()
    
    contexto = {
        'num_pedidos': num_pedidos,
        'num_libros': num_libros,
        'num_usuarios': num_usuarios,
    }
    return render(request, 'dashboard/home.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_ver_pedidos(request):
    query = request.GET.get('q')
    pedidos = Pedido.objects.all()
    
    if query:
        search_filter = Q()
        is_numeric_search = False
        
        try:
            query_int = int(query)
            search_filter |= Q(id=query_int)
            is_numeric_search = True
        except ValueError:
            pass
            
        try:
            query_dec = Decimal(query)
            search_filter |= Q(total_pagado=query_dec)
            is_numeric_search = True
        except InvalidOperation:
            pass
        
        
        if not is_numeric_search:
            search_filter = (
                Q(usuario__email__icontains=query) |
                Q(usuario__first_name__icontains=query) |
                Q(estado_pago__icontains=query) |
                Q(fecha_pedido__icontains=query) 
            )
            
        pedidos = pedidos.filter(search_filter).order_by('-fecha_pedido').distinct()
    else:
        pedidos = pedidos.order_by('-fecha_pedido')
        
    contexto = {
        'pedidos': pedidos,
        'search_query': query
    }
    return render(request, 'dashboard/ver_pedidos.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_editar_pedido(request, id_pedido):
    pedido = get_object_or_404(Pedido, id=id_pedido)

    if request.method == 'POST':
        form = PedidoStatusForm(request.POST, instance=pedido)
        if form.is_valid():
            form.save()
            messages.success(request, f'El estado del Pedido #{pedido.id} ha sido actualizado.')
            return redirect('dash_ver_pedidos')
    else:
        form = PedidoStatusForm(instance=pedido)

    contexto = {
        'form': form,
        'titulo_pagina': f'Editar Estado (Pedido #{pedido.id} - {pedido.usuario.email})'
    }
    
    return render(request, 'dashboard/form_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_ver_libros(request):
    query = request.GET.get('q')
    libros = Libro.objects.all()
    
    if query:
        search_filter = Q()
        is_numeric_search = False

        try:
            query_int = int(query)
            search_filter |= Q(id=query_int)
            is_numeric_search = True
        except ValueError:
            pass 

        try:
            query_dec = Decimal(query)
            search_filter |= Q(precio=query_dec)
            is_numeric_search = True
        except InvalidOperation:
            pass 
        
        
        if not is_numeric_search:
            search_filter = (
                Q(titulo__icontains=query) |
                Q(descripcion__icontains=query) |
                Q(estado_publicacion__icontains=query) |
                Q(formato__icontains=query) |
                Q(autores__nombre_autor__icontains=query) |
                Q(generos__nombre_genero__icontains=query)
            )
            
        libros = libros.filter(search_filter).order_by('id').distinct()
    else:
        libros = libros.order_by('id')
        
    contexto = {
        'libros': libros,
        'search_query': query
    }
    return render(request, 'dashboard/ver_libros.html', contexto)

# En dashboard/views.py

@login_required
@user_passes_test(es_admin)
def vista_agregar_libro(request):
    if request.method == 'POST':
        form = LibroForm(request.POST, request.FILES)
        if form.is_valid():
            # --- INICIO DEL CAMBIO ---
            
            # 1. Guardamos el libro nuevo y lo capturamos en una variable
            nuevo_libro = form.save() 
            
            messages.success(request, f'¡Libro "{nuevo_libro.titulo}" creado! Ahora puedes subir su contenido.')
            
            # 2. Redirigimos al usuario a la PÁGINA DE EDICIÓN de ese libro nuevo
            return redirect('dash_editar_libro', id_libro=nuevo_libro.id)
            
            # (La línea antigua era: return redirect('dash_ver_libros'))
            # --- FIN DEL CAMBIO ---
        else:
            messages.error(request, 'Hubo un error. Revisa el formulario.')
    else:
        form = LibroForm()
    
    contexto = {
        'form': form,
        'titulo_pagina': 'Agregar Nuevo Libro'
    }
    return render(request, 'dashboard/form_generico.html', contexto)


@login_required
@user_passes_test(es_admin)
def vista_editar_libro(request, id_libro):
    libro = get_object_or_404(Libro, id=id_libro)
    contenido_actual = ContenidoLibro.objects.filter(libro=libro).order_by('orden')

    # Inicializamos los TRES formularios
    form_libro = LibroForm(instance=libro)
    form_contenido_individual = ContenidoLibroForm() # Renombrado
    form_contenido_bulk = ContenidoBulkForm() # El nuevo

    if request.method == 'POST':
        form_type = request.POST.get('form_type')

        if form_type == 'form_libro':
            # --- 1. Se envió el formulario de INFORMACIÓN DEL LIBRO ---
            form_libro = LibroForm(request.POST, request.FILES, instance=libro)
            if form_libro.is_valid():
                form_libro.save()
                messages.success(request, '¡Información del libro actualizada!')
            else:
                messages.error(request, 'Error al actualizar el libro.')
            return redirect('dash_editar_libro', id_libro=id_libro)

        elif form_type == 'form_contenido_individual':
            # --- 2. Se envió el formulario de SUBIR UN SOLO ARCHIVO (Correcciones) ---
            form_contenido_individual = ContenidoLibroForm(request.POST, request.FILES)
            if form_contenido_individual.is_valid():
                nuevo_contenido = form_contenido_individual.save(commit=False)
                nuevo_contenido.libro = libro 
                nuevo_contenido.save()
                messages.success(request, '¡Contenido individual agregado!')
            else:
                messages.error(request, 'Error al subir el archivo individual.')
            return redirect('dash_editar_libro', id_libro=id_libro)

        elif form_type == 'form_contenido_bulk':
            # --- 3. Se envió el formulario de SUBIR DE GOLPE (NUEVO) ---
            form_bulk = ContenidoBulkForm(request.POST, request.FILES)
            if form_bulk.is_valid():
                # Obtenemos la lista de archivos
                archivos_subidos = request.FILES.getlist('archivos')

                # Los ordenamos por nombre (para que pagina_1.jpg vaya antes que pagina_10.jpg)
                # Esta es la magia que hacía tu script
                archivos_subidos.sort(key=lambda x: str(x.name)) 

                # Buscamos el último número de orden para continuar desde ahí
                ultimo_orden_obj = contenido_actual.last()
                orden_actual = (ultimo_orden_obj.orden + 1) if ultimo_orden_obj else 1

                for f in archivos_subidos:
                    ContenidoLibro.objects.create(
                        libro=libro, 
                        tipo_contenido='imagen', # Asumimos que son imágenes
                        archivo=f, 
                        orden=orden_actual
                    )
                    orden_actual += 1

                messages.success(request, f'¡Se subieron {len(archivos_subidos)} páginas de golpe!')
            else:
                messages.error(request, 'Error al subir los archivos.')
            return redirect('dash_editar_libro', id_libro=id_libro)

    contexto = {
        'form_libro': form_libro,
        'form_contenido_individual': form_contenido_individual, # Renombrado
        'form_contenido_bulk': form_contenido_bulk,           # El nuevo
        'contenido_actual': contenido_actual,
        'titulo_pagina': f'Editando Libro: {libro.titulo}',
        'libro': libro 
    }
    return render(request, 'dashboard/form_editar_libro.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_borrar_libro(request, id_libro):
    libro = get_object_or_404(Libro, id=id_libro)
    if request.method == 'POST':
        libro.delete()
        messages.success(request, f"El libro '{libro.titulo}' ha sido eliminado.")
        return redirect('dash_ver_libros')
    
    contexto = {
        'objeto': libro,
        'titulo_pagina': 'Borrar Libro',
        'url_cancelar': 'dash_ver_libros'
    }
    return render(request, 'dashboard/borrar_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_ver_usuarios(request):
    query = request.GET.get('q')
    usuarios = User.objects.all()
    
    if query:
        search_filter = Q()
        is_numeric_search = False

        try:
            query_int = int(query)
            search_filter |= Q(id=query_int)
            is_numeric_search = True
        except ValueError:
            pass
        
       
        if not is_numeric_search:
            search_filter = (
                Q(email__icontains=query) | 
                Q(first_name__icontains=query) | 
                Q(username__icontains=query)
            )
            
        usuarios = usuarios.filter(search_filter).order_by('id').distinct()
    else:
        usuarios = usuarios.order_by('id')
        
    contexto = {
        'usuarios': usuarios,
        'search_query': query
    }
    return render(request, 'dashboard/ver_usuarios.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_editar_usuario(request, id_usuario):
    usuario = get_object_or_404(User, id=id_usuario)
    if request.method == 'POST':
        form = UserForm(request.POST, instance=usuario)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Usuario actualizado exitosamente!')
            return redirect('dash_ver_usuarios')
        else:
            messages.error(request, 'Hubo un error. Revisa el formulario.')
    else:
        form = UserForm(instance=usuario)
    
    contexto = {
        'form': form,
        'titulo_pagina': f'Editar Usuario: {usuario.username}'
    }
    return render(request, 'dashboard/form_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_borrar_usuario(request, id_usuario):
    usuario = get_object_or_404(User, id=id_usuario)
    if usuario.is_superuser:
        messages.error(request, 'No puedes eliminar a un Superusuario.')
        return redirect('dash_ver_usuarios')
        
    if request.method == 'POST':
        usuario.delete()
        messages.success(request, f"El usuario '{usuario.username}' ha sido eliminado.")
        return redirect('dash_ver_usuarios')
    
    contexto = {
        'objeto': usuario,
        'titulo_pagina': 'Borrar Usuario',
        'url_cancelar': 'dash_ver_usuarios'
    }
    return render(request, 'dashboard/borrar_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_ver_generos(request):
    query = request.GET.get('q')
    generos = Genero.objects.all()
    
    if query:
        search_filter = Q()
        is_numeric_search = False

        try:
            query_int = int(query)
            search_filter |= Q(id=query_int)
            is_numeric_search = True
        except ValueError:
            pass
            
        
        if not is_numeric_search:
            search_filter = (
                Q(nombre_genero__icontains=query) |
                Q(descripcion_genero__icontains=query)
            )
        
        generos = generos.filter(search_filter).order_by('nombre_genero').distinct()
    else:
        generos = generos.order_by('nombre_genero')
        
    contexto = {
        'generos': generos,
        'search_query': query
    }
    return render(request, 'dashboard/ver_generos.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_agregar_genero(request):
    if request.method == 'POST':
        form = GeneroForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Género agregado exitosamente!')
            return redirect('dash_ver_generos')
    else:
        form = GeneroForm()
    
    contexto = {
        'form': form,
        'titulo_pagina': 'Agregar Nuevo Género'
    }
    return render(request, 'dashboard/form_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_editar_genero(request, id_genero):
    genero = get_object_or_404(Genero, id=id_genero)
    if request.method == 'POST':
        form = GeneroForm(request.POST, instance=genero)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Género actualizado exitosamente!')
            return redirect('dash_ver_generos')
    else:
        form = GeneroForm(instance=genero)
    
    contexto = {
        'form': form,
        'titulo_pagina': f'Editar Género: {genero.nombre_genero}'
    }
    return render(request, 'dashboard/form_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_borrar_genero(request, id_genero):
    genero = get_object_or_404(Genero, id=id_genero)
    if request.method == 'POST':
        genero.delete()
        messages.success(request, f"El género '{genero.nombre_genero}' ha sido eliminado.")
        return redirect('dash_ver_generos')
    
    contexto = {
        'objeto': genero,
        'titulo_pagina': 'Borrar Género',
        'url_cancelar': 'dash_ver_generos'
    }
    return render(request, 'dashboard/borrar_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_ver_autores(request):
    query = request.GET.get('q')
    autores = Autor.objects.all()
    
    if query:
        search_filter = Q()
        is_numeric_search = False

        try:
            query_int = int(query)
            search_filter |= Q(id=query_int)
            is_numeric_search = True
        except ValueError:
            pass
        
        
        if not is_numeric_search:
            search_filter = (
                Q(nombre_autor__icontains=query) |
                Q(biografia__icontains=query)
            )
        
        autores = autores.filter(search_filter).order_by('nombre_autor').distinct()
    else:
        autores = autores.order_by('nombre_autor')

    contexto = {
        'autores': autores,
        'search_query': query
    }
    return render(request, 'dashboard/ver_autores.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_agregar_autor(request):
    if request.method == 'POST':
        form = AutorForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Autor agregado exitosamente!')
            return redirect('dash_ver_autores')
    else:
        form = AutorForm()
    
    contexto = {
        'form': form,
        'titulo_pagina': 'Agregar Nuevo Autor'
    }
    return render(request, 'dashboard/form_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_editar_autor(request, id_autor):
    autor = get_object_or_404(Autor, id=id_autor)
    if request.method == 'POST':
        form = AutorForm(request.POST, request.FILES, instance=autor)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Autor actualizado exitosamente!')
            return redirect('dash_ver_autores')
    else:
        form = AutorForm(instance=autor)
    
    contexto = {
        'form': form,
        'titulo_pagina': f'Editar Autor: {autor.nombre_autor}'
    }
    return render(request, 'dashboard/form_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_borrar_autor(request, id_autor):
    autor = get_object_or_404(Autor, id=id_autor)
    if request.method == 'POST':
        autor.delete()
        messages.success(request, f"El autor '{autor.nombre_autor}' ha sido eliminado.")
        return redirect('dash_ver_autores')
    
    contexto = {
        'objeto': autor,
        'titulo_pagina': 'Borrar Autor',
        'url_cancelar': 'dash_ver_autores'
    }
    return render(request, 'dashboard/borrar_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_agregar_usuario(request):
    if request.method == 'POST':
        form = NuevoUsuarioForm(request.POST)
        if form.is_valid():
            
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            nombre = form.cleaned_data['first_name']
            rol = form.cleaned_data['rol']
            
           
            if User.objects.filter(username=email).exists():
                messages.error(request, 'Ese correo ya está registrado.')
            else:
                
                usuario = User.objects.create_user(username=email, email=email, password=password)
                usuario.first_name = nombre
                
                
                if rol == 'admin':
                    usuario.is_staff = True
                    usuario.is_superuser = True
                elif rol == 'staff':
                    usuario.is_staff = True
                    usuario.is_superuser = False
                else: 
                    usuario.is_staff = False
                    usuario.is_superuser = False
                
                usuario.save()
                messages.success(request, f'Usuario {email} creado exitosamente como {rol}.')
                return redirect('dash_ver_usuarios')
    else:
        form = NuevoUsuarioForm()
    
    contexto = {
        'form': form,
        'titulo_pagina': 'Agregar Nuevo Usuario'
    }
    
    return render(request, 'dashboard/form_generico.html', contexto)

@login_required
@user_passes_test(es_admin)
def vista_borrar_contenido(request, id_libro, id_contenido):
    
    contenido = get_object_or_404(ContenidoLibro, id=id_contenido)

    
    if contenido.libro.id != id_libro:
        messages.error(request, 'Error: El contenido no pertenece a este libro.')
        return redirect('dash_editar_libro', id_libro=id_libro)

   
    contenido.delete()

    messages.success(request, f"El archivo de contenido '{contenido.archivo.name}' ha sido eliminado.")
    
    return redirect('dash_editar_libro', id_libro=id_libro)